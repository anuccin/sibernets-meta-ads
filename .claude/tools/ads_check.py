#!/usr/bin/env python3
"""House-rule check for ad copy in a change file. Exit 1 on any error.

Usage: python3 .claude/tools/ads_check.py changes/<file>.json [--site PATH_TO_sibernets-website]

Checks every create_ad op: length limits from config.json, banned claims (Sibernets has no CSLB license; no invented
reviews, ratings, guarantees, discounts or urgency), every $ amount must appear verbatim on the site (blog / home page),
links must go to sibernets.com, and "warranty" must be tied to workmanship.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CFG = json.loads((ROOT / "config.json").read_text())["creative"]

BANNED = [
    (r"\blicen[cs]ed\b|\bCSLB\b|contractor\s+licen[cs]e|licen[cs]e\s*(number|no\.?|#)", "no CSLB license: never say licensed"),
    (r"\bcertified\b|\baward", "no certifications/awards on file"),
    (r"\bguarantee", "no guarantees (warranty covers workmanship only)"),
    (r"\b(best|#1|number one|top[- ]rated|cheapest|lowest price)\b", "superlative / unverifiable claim"),
    (r"\b\d(\.\d)?\s*(stars?|★)|\breviews?\b|\brated\b|\btestimonial", "no ratings or reviews in ads"),
    (r"\b\d+\+?\s*(years|yrs)\b|\b\d[\d,]*\+?\s*(installs|installations|clients|customers|homes)\b",
     "no years-in-business or install counts (not on file)"),
    (r"\b\d+\s*%\s*off\b|\bdiscount|\bsale\b|\bdeal\b|\bpromo", "no discounts we don't offer"),
    (r"limited time|today only|act now|hurry|last chance|only \d+ (spots|slots)", "fake urgency"),
    (r"\bfree (install|installation|camera|equipment|service call)", "only the estimate is free"),
    (r"!!|\bDM now\b", "salesy punctuation / CTA"),
]


def site_text(site):
    if not site:
        return None
    parts = [p.read_text(errors="ignore") for p in Path(site).glob("*.html")]
    parts += [p.read_text(errors="ignore") for p in Path(site, "blog").glob("*.html")]
    return re.sub(r"\s+", " ", " ".join(parts)).replace("&ndash;", "–").replace("&#8211;", "–")


def check(change, site=None):
    errors, warnings = [], []
    text_site = site_text(site)
    if text_site is None:
        warnings.append("site repo not given: $ amounts were not verified against sibernets.com")
    for op in change.get("ops", []):
        if op.get("op") != "create_ad":
            continue
        n = op.get("name", "?")
        body = " ".join(op.get(k, "") for k in ("primary_text", "headline", "description"))
        for k, lim in (("primary_text", "primary_text_max"), ("headline", "headline_max"),
                       ("description", "description_max")):
            if len(op.get(k, "")) > CFG[lim]:
                errors.append(f"{n}: {k} {len(op[k])} > {CFG[lim]} chars")
        first_line = op.get("primary_text", "").split("\n")[0]
        if len(first_line) > CFG["primary_text_hook_chars"]:
            warnings.append(f"{n}: first line {len(first_line)} chars; Meta cuts around {CFG['primary_text_hook_chars']}")
        for rx, why in BANNED:
            m = re.search(rx, body, re.I)
            if m:
                errors.append(f"{n}: '{m.group(0)}' -> {why}")
        if re.search(r"warrant", body, re.I) and not re.search(r"workmanship", body, re.I):
            errors.append(f"{n}: warranty must say 'workmanship' (no equipment warranty)")
        for amt in re.findall(r"\$[\d,]+(?:\s*[–-]\s*\$[\d,]+)?", body):
            norm = amt.replace("-", "–").replace(" ", "")
            if text_site is not None and norm not in text_site.replace(" ", ""):
                errors.append(f"{n}: price {amt} is not on the site; use a published range verbatim")
        link = op.get("link")
        if link and not link.startswith("https://sibernets.com"):
            errors.append(f"{n}: link must go to https://sibernets.com")
        if op.get("image") is None:
            errors.append(f"{n}: image ref missing")
    return errors, warnings


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    site = sys.argv[sys.argv.index("--site") + 1] if "--site" in sys.argv else None
    errors, warnings = check(json.loads(Path(sys.argv[1]).read_text()), site)
    for w in warnings:
        print("WARN ", w)
    for e in errors:
        print("ERROR", e)
    print("OK" if not errors else f"{len(errors)} error(s)")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
