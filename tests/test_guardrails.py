"""Offline tests: python3 -m unittest discover -s tests  (no token, no network)."""
import copy
import datetime as dt
import json
import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / ".claude" / "tools"))
import ads_check  # noqa: E402
import meta_api as M  # noqa: E402

FIRST = json.loads((ROOT / "changes" / "2026-12-cameras-test-01.json").read_text())
TODAY = dt.date(2026, 12, 2)


def state(budget_cents=1000, created="2026-11-20", status="ACTIVE"):
    return {
        "campaigns": [{"id": "c1", "name": "SIB | Cameras | Leads | Test 01", "status": "ACTIVE"}],
        "adsets": [{"id": "s1", "name": "SIB | Cameras | SFV 15mi | Website Lead", "status": status,
                    "daily_budget": str(budget_cents), "created_time": created + "T10:00:00-0800"}],
        "ads": [{"id": "a1", "name": "SIB | Cameras | A price", "status": "ACTIVE"}],
    }


def budget_change(usd):
    return {"id": "t", "ops": [{"op": "set_daily_budget",
                                "target": {"name": "SIB | Cameras | SFV 15mi | Website Lead"},
                                "daily_budget_usd": usd}]}


class Guardrails(unittest.TestCase):
    def test_first_change_is_valid(self):
        self.assertEqual(M.validate(FIRST, today=TODAY), [])

    def test_total_daily_cap(self):
        c = copy.deepcopy(FIRST)
        c["ops"][1]["daily_budget_usd"] = 15
        with self.assertRaisesRegex(M.GuardrailError, "cap"):
            M.validate(c, today=TODAY)

    def test_budget_step_over_20pct(self):
        with self.assertRaisesRegex(M.GuardrailError, "exceeds"):
            M.validate(budget_change(13), state(1000), today=TODAY)

    def test_budget_step_ok_but_cap_hit(self):
        with self.assertRaisesRegex(M.GuardrailError, "cap"):
            M.validate(budget_change(11.5), state(1000), today=TODAY)

    def test_budget_cut_ok(self):
        self.assertEqual(M.validate(budget_change(8), state(1000), today=TODAY), [])

    def test_learning_phase_blocks_edit(self):
        with self.assertRaisesRegex(M.GuardrailError, "learning"):
            M.validate(budget_change(8), state(1000, created="2026-11-30"), today=TODAY)

    def test_name_prefix(self):
        c = {"id": "t", "ops": [{"op": "set_status", "target": {"name": "Someone else's ad"}, "status": "PAUSED"}]}
        with self.assertRaisesRegex(M.GuardrailError, "must start with"):
            M.validate(c, today=TODAY)

    def test_no_delete(self):
        c = {"id": "t", "ops": [{"op": "set_status", "target": {"name": "SIB | x"}, "status": "DELETED"}]}
        with self.assertRaisesRegex(M.GuardrailError, "nothing is deleted"):
            M.validate(c, today=TODAY)

    def test_unknown_action(self):
        c = {"id": "t", "ops": [{"op": "delete_ad", "name": "SIB | x"}]}
        with self.assertRaisesRegex(M.GuardrailError, "not allowed"):
            M.validate(c, today=TODAY)

    def test_max_active_ads(self):
        c = copy.deepcopy(FIRST)
        ad = c["ops"][-1]
        for n in range(2):
            extra = dict(ad, name=f"SIB | extra {n}")
            c["ops"].append(extra)
        with self.assertRaisesRegex(M.GuardrailError, "active ads"):
            M.validate(c, today=TODAY)

    def test_month_projection_warning(self):
        w = M.validate(FIRST, mtd_spend=250, today=TODAY)
        self.assertTrue(any("projected" in x for x in w))

    def test_landing_url(self):
        u = M.landing_url("SIB | Cameras | Leads | Test 01", "SIB | Cameras | A price")
        self.assertEqual(u, "https://sibernets.com/?utm_source=meta&utm_medium=paid_social"
                            "&utm_campaign=cameras_leads_test_01&utm_content=cameras_a_price#contact")


class ApplyDryRun(unittest.TestCase):
    def setUp(self):
        os.environ.update(META_ACCESS_TOKEN="x", META_AD_ACCOUNT_ID="123", META_PAGE_ID="456")
        self._ls, self._mtd = M.live_state, M.month_to_date_spend
        M.month_to_date_spend = lambda: 0.0

    def tearDown(self):
        M.live_state, M.month_to_date_spend = self._ls, self._mtd

    def test_dry_run_empty_account(self):
        M.live_state = lambda: {"campaigns": [], "adsets": [], "ads": []}
        log = M.apply(FIRST, dry_run=True)
        self.assertEqual(len(log["results"]), len(FIRST["ops"]))
        self.assertTrue(all("skipped" not in r for r in log["results"]))

    def test_rerun_is_idempotent(self):
        M.live_state = lambda: state() | {"ads": [{"id": "a1", "name": "SIB | Cameras | A price", "status": "ACTIVE"},
                                                  {"id": "a2", "name": "SIB | Cameras | B porch", "status": "ACTIVE"}]}
        log = M.apply(FIRST, dry_run=True)
        skipped = [r for r in log["results"] if r.get("skipped") == "exists"]
        self.assertEqual(len(skipped), 4)  # campaign, ad set, two ads; images are re-uploaded (same hash)


class CopyCheck(unittest.TestCase):
    def ad(self, text):
        return {"ops": [{"op": "create_ad", "name": "SIB | t", "image": "i", "primary_text": text, "headline": "H"}]}

    def test_first_change_clean(self):
        self.assertEqual(ads_check.check(FIRST)[0], [])

    def test_licensed_banned(self):
        self.assertTrue(ads_check.check(self.ad("Licensed and insured installers"))[0])

    def test_warranty_needs_workmanship(self):
        self.assertTrue(ads_check.check(self.ad("Lifetime warranty on everything"))[0])
        self.assertFalse(ads_check.check(self.ad("Lifetime warranty on our workmanship"))[0])

    def test_reviews_and_counts_banned(self):
        self.assertTrue(ads_check.check(self.ad("Rated 5 stars by 200+ homes"))[0])

    def test_unpublished_price(self):
        site = ROOT.parent / "sibernets-website"
        if not site.is_dir():
            self.skipTest("site repo not cloned next to this one")
        self.assertTrue(ads_check.check(self.ad("Cameras from $99"), site)[0])


if __name__ == "__main__":
    unittest.main()
