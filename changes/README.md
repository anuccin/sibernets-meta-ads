# Change files

One JSON file = one approved set of account changes. The agent proposes it in a PR; when Art merges, the next run
applies it with `meta_api.py apply` and writes `applied/<id>.json`. Re-applying is safe (objects are found by name).

```json
{
  "id": "2026-12-10-pause-b",
  "summary_ru": "Что и почему, одной-двумя строками",
  "ops": [ ... ]
}
```

| op | fields |
|---|---|
| `create_campaign` | `ref`, `name`, `objective` (OUTCOME_LEADS), `status`, optional `special_ad_categories` |
| `create_adset` | `ref`, `campaign` (ref or existing name), `name`, `daily_budget_usd`, `event` (LEAD), `status`, optional `radius_miles`, `age_min`, `start_time` |
| `upload_image` | `ref`, `path` (PNG/JPG in this repo) |
| `create_ad` | `adset` (ref or name), `campaign_name`, `name`, `image` (ref), `primary_text`, `headline`, `description`, `cta` (GET_QUOTE), `status`, optional `link` |
| `set_status` | `target: {"name": …, "kind": "ads" \| "adsets" \| "campaigns"}`, `status` (ACTIVE / PAUSED) |
| `set_daily_budget` | `target: {"name": …}`, `daily_budget_usd` |

All names start with `SIB |`. Links get UTM automatically:
`utm_source=meta&utm_medium=paid_social&utm_campaign=<campaign>&utm_content=<ad>` → visible in Netlify Forms (landing-page field).
Checks before commit: `ads_check.py <file> --site <site repo>` and `meta_api.py validate <file> --snapshot <latest>`.
