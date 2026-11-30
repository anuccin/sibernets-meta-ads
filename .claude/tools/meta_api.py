#!/usr/bin/env python3
"""Small, guarded Meta Marketing API client for the Sibernets Meta Ads agent. Standard library only.

Commands
  check                         token, ad account, page and pixel are reachable (read-only)
  snapshot [--out FILE]         campaigns / ad sets / ads + insights (7d, 14d, month to date) -> JSON
  validate CHANGE.json [--snapshot FILE]   offline guardrail check of a change file (no network without --live)
  apply CHANGE.json [--dry-run]            validate against the live account, then execute; prints a JSON log

Env: META_ACCESS_TOKEN, META_AD_ACCOUNT_ID (digits or act_...), META_PAGE_ID, optional META_IG_ACTOR_ID.
The token is sent in the POST body / Authorization header, never printed.

Change file format: see changes/README.md. Every object the agent creates or edits must carry the name prefix from
config.json (guardrails.name_prefix). Nothing is ever deleted.
"""
import argparse
import base64
import datetime as dt
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = json.loads((ROOT / "config.json").read_text())
G = CONFIG["guardrails"]
API = f"https://graph.facebook.com/{CONFIG['graph_api_version']}"
TZ = dt.timezone(dt.timedelta(hours=-8))  # LA standard time; only used for month boundaries


class GuardrailError(Exception):
    pass


# ---------------------------------------------------------------- HTTP
def _token():
    t = os.environ.get("META_ACCESS_TOKEN", "").strip()
    if not t:
        raise SystemExit("MISSING: env META_ACCESS_TOKEN is not set. Stop and report it; do not guess data.")
    return t


def account_id():
    a = os.environ.get(CONFIG["account"]["ad_account_env"], "").strip()
    if not a:
        raise SystemExit("MISSING: env META_AD_ACCOUNT_ID is not set.")
    return a if a.startswith("act_") else f"act_{a}"


def page_id():
    p = os.environ.get(CONFIG["account"]["page_env"], "").strip()
    if not p:
        raise SystemExit("MISSING: env META_PAGE_ID is not set.")
    return p


def _request(method, path, params=None, files=None):
    url = f"{API}/{path.lstrip('/')}"
    params = {k: (json.dumps(v) if isinstance(v, (dict, list)) else v) for k, v in (params or {}).items()}
    headers = {"Authorization": f"Bearer {_token()}"}
    data = None
    if method == "GET":
        url += "?" + urllib.parse.urlencode(params)
    else:
        data = urllib.parse.urlencode(params).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read().decode()).get("error", {})
        except Exception:
            err = {"message": f"HTTP {e.code}"}
        msg = err.get("error_user_msg") or err.get("message")
        raise SystemExit(f"META API ERROR {err.get('code')}/{err.get('error_subcode')}: {msg} (path: {path.split('?')[0]})")
    except urllib.error.URLError as e:
        raise SystemExit(f"NETWORK ERROR: {e.reason}. Is graph.facebook.com in the environment's allowed domains?")


def get(path, **params):
    return _request("GET", path, params)


def get_all(path, **params):
    params.setdefault("limit", 200)
    out, res = [], get(path, **params)
    while True:
        out += res.get("data", [])
        nxt = res.get("paging", {}).get("cursors", {}).get("after")
        if not nxt or not res.get("paging", {}).get("next"):
            return out
        res = get(path, after=nxt, **params)


def post(path, **params):
    return _request("POST", path, params)


# ---------------------------------------------------------------- read
CAMPAIGN_FIELDS = "id,name,status,effective_status,objective,special_ad_categories,created_time,updated_time"
ADSET_FIELDS = ("id,name,campaign_id,status,effective_status,daily_budget,lifetime_budget,optimization_goal,"
                "created_time,updated_time,start_time,end_time,learning_stage_info")
AD_FIELDS = "id,name,adset_id,campaign_id,status,effective_status,created_time,updated_time,creative{id,name}"
INSIGHT_FIELDS = ("ad_id,ad_name,adset_id,campaign_id,spend,impressions,reach,frequency,clicks,inline_link_clicks,"
                  "inline_link_click_ctr,cpm,actions,cost_per_action_type,quality_ranking,engagement_rate_ranking,"
                  "conversion_rate_ranking")


def live_state():
    act = account_id()
    return {
        "campaigns": get_all(f"{act}/campaigns", fields=CAMPAIGN_FIELDS),
        "adsets": get_all(f"{act}/adsets", fields=ADSET_FIELDS),
        "ads": get_all(f"{act}/ads", fields=AD_FIELDS),
    }


def month_to_date_spend():
    res = get(f"{account_id()}/insights", fields="spend", date_preset="this_month")
    return float(res["data"][0]["spend"]) if res.get("data") else 0.0


def cmd_check(_):
    act = account_id()
    acc = get(act, fields="name,account_status,currency,timezone_name,amount_spent,spend_cap,disable_reason")
    page = get(page_id(), fields="name")
    pix = get(CONFIG["account"]["pixel_id"], fields="name,last_fired_time")
    print(json.dumps({"ad_account": acc, "page": page, "pixel": pix}, indent=2))
    if acc.get("currency") != "USD":
        print("WARNING: account currency is not USD; budgets in this repo are USD.")
    if str(acc.get("account_status")) != "1":
        print(f"WARNING: account_status={acc.get('account_status')} (1 = active).")
    if not acc.get("spend_cap") or acc.get("spend_cap") == "0":
        print("WARNING: no account spending limit set in Ads Manager. Ask Art to set one as a hard backstop.")


def cmd_snapshot(args):
    act = account_id()
    snap = {"taken_at": dt.datetime.now(dt.timezone.utc).isoformat(), "api": CONFIG["graph_api_version"]}
    snap.update(live_state())
    snap["insights"] = {}
    for preset in ("last_7d", "last_14d", "this_month", "last_month"):
        snap["insights"][preset] = get_all(f"{act}/insights", level="ad", fields=INSIGHT_FIELDS, date_preset=preset)
    snap["account_month_to_date_spend"] = month_to_date_spend()
    text = json.dumps(snap, indent=2)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
        print(f"snapshot written: {args.out}")
    else:
        print(text)


# ---------------------------------------------------------------- guardrails
def cents(usd):
    return int(round(float(usd) * 100))


def days_left_in_month(today=None):
    today = today or dt.datetime.now(TZ).date()
    nxt = (today.replace(day=28) + dt.timedelta(days=4)).replace(day=1)
    return (nxt - today).days


def _by_name(state, kind, name):
    hits = [o for o in state.get(kind, []) if o.get("name") == name and o.get("status") != "DELETED"]
    return hits[0] if hits else None


def validate(change, state=None, mtd_spend=None, today=None):
    """Raise GuardrailError on the first violation. Returns a list of warnings."""
    warnings = []
    state = state or {"campaigns": [], "adsets": [], "ads": []}
    today = today or dt.datetime.now(TZ).date()
    prefix = G["name_prefix"]
    if not change.get("id") or not change.get("ops"):
        raise GuardrailError("change file needs 'id' and a non-empty 'ops' list")

    # projected daily budgets and active ads after the change
    budgets = {a["name"]: int(a.get("daily_budget") or 0) for a in state["adsets"]
               if a.get("status") == "ACTIVE" and a.get("daily_budget")}
    active_ads = {a["name"] for a in state["ads"] if a.get("status") == "ACTIVE"}

    for i, op in enumerate(change["ops"]):
        kind = op.get("op")
        where = f"op #{i + 1} ({kind})"
        if kind not in G["allowed_actions"]:
            raise GuardrailError(f"{where}: action not allowed. Allowed: {G['allowed_actions']}")
        name = op.get("name") or (op.get("target") or {}).get("name")
        if kind != "upload_image" and (not name or not name.startswith(prefix)):
            raise GuardrailError(f"{where}: name must start with '{prefix}' (got {name!r})")

        if kind == "create_campaign":
            if op.get("objective", "OUTCOME_LEADS") not in ("OUTCOME_LEADS", "OUTCOME_TRAFFIC", "OUTCOME_AWARENESS"):
                raise GuardrailError(f"{where}: objective not allowed")
        elif kind == "create_adset":
            if "daily_budget_usd" not in op:
                raise GuardrailError(f"{where}: daily_budget_usd is required (lifetime budgets are not used)")
            if op.get("status", "ACTIVE") == "ACTIVE":
                budgets[name] = cents(op["daily_budget_usd"])
            r = op.get("radius_miles", CONFIG["targeting_defaults"]["radius_miles"])
            if not (1 <= float(r) <= 30):
                raise GuardrailError(f"{where}: radius_miles must be 1-30")
        elif kind == "set_daily_budget":
            cur = _by_name(state, "adsets", name)
            if state["adsets"] and not cur:
                raise GuardrailError(f"{where}: ad set {name!r} not found in the account")
            if cur:
                old = int(cur.get("daily_budget") or 0)
                new = cents(op["daily_budget_usd"])
                if old and abs(new - old) / old * 100 > G["max_budget_step_pct"] + 0.01:
                    raise GuardrailError(f"{where}: budget step {old / 100:.2f} -> {new / 100:.2f} exceeds "
                                         f"{G['max_budget_step_pct']}%")
                created = dt.date.fromisoformat(cur["created_time"][:10])
                if (today - created).days < G["min_days_between_edits_per_adset"]:
                    raise GuardrailError(f"{where}: ad set is younger than {G['min_days_between_edits_per_adset']} "
                                         f"days (learning phase); wait")
                if cur.get("status") == "ACTIVE":
                    budgets[name] = new
            else:
                budgets[name] = cents(op["daily_budget_usd"])
        elif kind == "set_status":
            if op.get("status") not in ("ACTIVE", "PAUSED"):
                raise GuardrailError(f"{where}: status must be ACTIVE or PAUSED (nothing is deleted)")
            tk = op["target"].get("kind", "ads")
            if tk == "ads":
                (active_ads.add if op["status"] == "ACTIVE" else active_ads.discard)(name)
            elif tk == "adsets":
                cur = _by_name(state, "adsets", name)
                if op["status"] == "PAUSED":
                    budgets.pop(name, None)
                elif cur and cur.get("daily_budget"):
                    budgets[name] = int(cur["daily_budget"])
        elif kind == "create_ad":
            for field, lim in (("headline", "headline_max"), ("primary_text", "primary_text_max"),
                               ("description", "description_max")):
                if len(op.get(field, "")) > CONFIG["creative"][lim]:
                    raise GuardrailError(f"{where}: {field} longer than {CONFIG['creative'][lim]} chars")
            if not op.get("primary_text") or not op.get("headline"):
                raise GuardrailError(f"{where}: primary_text and headline are required")
            if op.get("status", "ACTIVE") == "ACTIVE":
                active_ads.add(name)
        elif kind == "upload_image":
            p = ROOT / op["path"]
            if not p.is_file():
                raise GuardrailError(f"{where}: image file not found: {op['path']}")

    total = sum(budgets.values()) / 100
    if total > G["max_total_daily_budget_usd"] + 1e-9:
        raise GuardrailError(f"total active daily budget would be ${total:.2f} > cap ${G['max_total_daily_budget_usd']}")
    if len(active_ads) > G["max_active_ads"]:
        raise GuardrailError(f"{len(active_ads)} active ads > max {G['max_active_ads']} (budget can't feed them)")
    if mtd_spend is not None:
        projected = mtd_spend + total * days_left_in_month(today)
        if projected > G["monthly_spend_cap_usd"]:
            warnings.append(f"projected month spend ${projected:.0f} > cap ${G['monthly_spend_cap_usd']}: "
                            f"lower budgets or rely on the account spending limit")
    return warnings


# ---------------------------------------------------------------- apply
def landing_url(campaign, ad):
    L = CONFIG["landing"]
    slug = lambda s: "".join(c.lower() if c.isalnum() else "_" for c in s.replace(G["name_prefix"], "")).strip("_")
    utm = L["utm"].format(campaign=slug(campaign), ad=slug(ad))
    while "__" in utm:
        utm = utm.replace("__", "_")
    return f"{L['url']}?{utm}{L.get('anchor', '')}"


def targeting(op):
    T = CONFIG["targeting_defaults"]
    c = op.get("center", T["center"])
    t = {
        "geo_locations": {
            "custom_locations": [{"latitude": c["latitude"], "longitude": c["longitude"],
                                  "radius": op.get("radius_miles", T["radius_miles"]), "distance_unit": "mile"}],
            "location_types": T["location_types"],
        },
        "age_min": op.get("age_min", T["age_min"]),
        "targeting_automation": {"advantage_audience": 1 if T["advantage_audience"] else 0},
    }
    return t


def apply(change, dry_run=False):
    act = account_id()
    state = live_state()
    mtd = month_to_date_spend()
    warnings = validate(change, state, mtd)
    log = {"change_id": change["id"], "dry_run": dry_run, "warnings": warnings, "results": [],
           "at": dt.datetime.now(dt.timezone.utc).isoformat()}
    refs = {}
    camp_names = {}

    def resolve(ref, kind):
        if ref in refs:
            return refs[ref]
        o = _by_name(state, kind, ref)
        if o:
            return o["id"]
        raise GuardrailError(f"cannot resolve {kind} reference {ref!r}")

    for op in change["ops"]:
        kind, name = op["op"], op.get("name") or (op.get("target") or {}).get("name")
        res = {"op": kind, "name": name}
        if kind == "create_campaign":
            ex = _by_name(state, "campaigns", name)
            if ex:
                refs[op.get("ref", name)] = ex["id"]; res["skipped"] = "exists"; res["id"] = ex["id"]
            else:
                params = dict(name=name, objective=op.get("objective", "OUTCOME_LEADS"),
                              status=op.get("status", "ACTIVE"),
                              special_ad_categories=op.get("special_ad_categories",
                                                           CONFIG["targeting_defaults"]["special_ad_categories"]),
                              buying_type="AUCTION", is_adset_budget_sharing_enabled=False)
                if params["special_ad_categories"]:
                    params["special_ad_category_country"] = ["US"]
                res["id"] = "DRY" if dry_run else post(f"{act}/campaigns", **params)["id"]
                refs[op.get("ref", name)] = res["id"]
            camp_names[refs[op.get("ref", name)]] = name
        elif kind == "create_adset":
            ex = _by_name(state, "adsets", name)
            if ex:
                refs[op.get("ref", name)] = ex["id"]; res["skipped"] = "exists"; res["id"] = ex["id"]
            else:
                cid = resolve(op["campaign"], "campaigns")
                params = dict(name=name, campaign_id=cid, daily_budget=cents(op["daily_budget_usd"]),
                              billing_event="IMPRESSIONS", bid_strategy="LOWEST_COST_WITHOUT_CAP",
                              optimization_goal=op.get("optimization_goal", "OFFSITE_CONVERSIONS"),
                              promoted_object={"pixel_id": CONFIG["account"]["pixel_id"],
                                               "custom_event_type": op.get("event", "LEAD")},
                              destination_type="WEBSITE", targeting=targeting(op),
                              status=op.get("status", "ACTIVE"))
                if op.get("start_time"):
                    params["start_time"] = op["start_time"]
                res["id"] = "DRY" if dry_run else post(f"{act}/adsets", **params)["id"]
                refs[op.get("ref", name)] = res["id"]
        elif kind == "upload_image":
            data = (ROOT / op["path"]).read_bytes()
            if dry_run:
                refs[op["ref"]] = "DRYHASH"
            else:
                out = post(f"{act}/adimages", bytes=base64.b64encode(data).decode(), name=Path(op["path"]).name)
                refs[op["ref"]] = next(iter(out["images"].values()))["hash"]
            res["hash"] = refs[op["ref"]]
        elif kind == "create_ad":
            ex = _by_name(state, "ads", name)
            if ex:
                res["skipped"] = "exists"; res["id"] = ex["id"]
            else:
                adset_id = resolve(op["adset"], "adsets")
                cname = op.get("campaign_name") or next(iter(camp_names.values()), "campaign")
                link = op.get("link") or landing_url(cname, name)
                link_data = {"image_hash": refs.get(op["image"], op["image"]), "link": link,
                             "message": op["primary_text"], "name": op["headline"],
                             "call_to_action": {"type": op.get("cta", CONFIG["creative"]["default_cta"]),
                                                "value": {"link": link}}}
                if op.get("description"):
                    link_data["description"] = op["description"]
                story = {"page_id": page_id(), "link_data": link_data}
                ig = os.environ.get(CONFIG["account"]["instagram_actor_env"], "").strip()
                if ig:
                    story["instagram_user_id"] = ig
                creative = {"name": name, "object_story_spec": story,
                            "degrees_of_freedom_spec": {"creative_features_spec": {
                                f: {"enroll_status": "OPT_OUT"} for f in CONFIG["creative"]["opt_out_features"]}}}
                if dry_run:
                    res["id"] = "DRY"; res["link"] = link
                else:
                    cr = post(f"{act}/adcreatives", **creative)
                    res["creative_id"] = cr["id"]
                    res["id"] = post(f"{act}/ads", name=name, adset_id=adset_id,
                                     creative={"creative_id": cr["id"]}, status=op.get("status", "ACTIVE"))["id"]
                    res["link"] = link
        elif kind == "set_status":
            tk = op["target"].get("kind", "ads")
            o = _by_name(state, tk, name)
            if not o:
                raise GuardrailError(f"{tk} {name!r} not found")
            if o["status"] == op["status"]:
                res["skipped"] = "already " + op["status"]
            elif not dry_run:
                post(o["id"], status=op["status"])
            res["id"] = o["id"]
        elif kind == "set_daily_budget":
            o = _by_name(state, "adsets", name)
            if int(o.get("daily_budget") or 0) == cents(op["daily_budget_usd"]):
                res["skipped"] = "already set"
            elif not dry_run:
                post(o["id"], daily_budget=cents(op["daily_budget_usd"]))
            res["id"] = o["id"]
        log["results"].append(res)
    return log


def load_change(path):
    return json.loads(Path(path).read_text())


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    s = sub.add_parser("snapshot"); s.add_argument("--out")
    v = sub.add_parser("validate"); v.add_argument("change"); v.add_argument("--snapshot")
    a = sub.add_parser("apply"); a.add_argument("change"); a.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    try:
        if args.cmd == "check":
            cmd_check(args)
        elif args.cmd == "snapshot":
            cmd_snapshot(args)
        elif args.cmd == "validate":
            snap = json.loads(Path(args.snapshot).read_text()) if args.snapshot else None
            w = validate(load_change(args.change), snap,
                         snap.get("account_month_to_date_spend") if snap else None)
            print(json.dumps({"ok": True, "warnings": w}, indent=2))
        elif args.cmd == "apply":
            print(json.dumps(apply(load_change(args.change), args.dry_run), indent=2))
    except GuardrailError as e:
        print(f"GUARDRAIL: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
