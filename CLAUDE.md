# sibernets-meta-ads — instructions for Claude

Paid Meta (Facebook / Instagram) ads for Sibernets. Not connected to Netlify: merges here cost nothing.
Weekly agent prompt: `.claude/meta-ads-prompt.md`. Business facts: `sibernets-website/.claude/product-marketing.md`
(read-only, never copied here). Shared experience: `sibernets-ai-agent/playbook/`.

## Layout
- `config.json` — caps, targeting, KPI. **Art edits it; agents never do.**
- `changes/` — proposed account changes (JSON, format in `changes/README.md`). Merged = approved.
- `applied/` — what the agent actually did in the account (one JSON log per change id).
- `data/snapshots/` — weekly account data. `reports/` — weekly reports for Art (Russian).
- `creatives/` — ad images (`cards.json` + PNG), `creatives/inbox/` — Art's real photos. `feedback.md` — Art's notes.
- `.claude/tools/meta_api.py` (Graph API, guardrails), `ads_check.py` (copy rules), `ad_cards.py` (brand cards, Pillow).
- Skills in `.claude/skills/` (coreyhaines31/marketingskills, MIT): ads, ad-creative, conversion-tracking,
  copywriting, offers.

## Rules
1. Never push to `main`, never merge. Runs work on `claude/meta-<date>` and open a PR (REST API).
2. The ad account changes **only** through `meta_api.py apply` of a change file that is on `main`. No manual API calls
   that write, no Ads Manager actions, nothing deleted (pause only), only objects named `SIB | …`.
3. Guardrails in `config.json` are hard limits (monthly cap, total daily budget, ±20% steps, 7-day learning, max ads).
   If a good idea needs a higher limit, ask Art in the report.
4. Never fabricate reviews, ratings, client stories, statistics, certifications, offers or prices. **No "licensed"**
   (no CSLB license). Warranty = workmanship only. Prices only verbatim from the site. Unknown → `TODO(Art):`.
5. Meta AI creative enhancements stay off; no AI-generated or stock images of people, homes or installs.
6. No numbers you did not fetch. Missing token / API error → say so on the PR's first line.
7. Never print or commit `META_ACCESS_TOKEN` or other secrets. Snapshots hold account metrics only, no lead PII.
8. Write only in this repo. Lessons for other agents: one-file PR to `sibernets-ai-agent/playbook/inbox/`.
