#!/usr/bin/env python3
"""Render branded Sibernets social cards (PNG) from a JSON spec.

Usage:
    python3 .claude/tools/social_cards.py 2026-W47/01-camera-placement-mistakes/cards.json
    python3 .claude/tools/social_cards.py spec.json --out some/dir

Writes slide-01.png, slide-02.png ... next to the spec (or into --out).
Needs only Pillow (pip install pillow). Fonts live in .claude/tools/fonts (SIL OFL).

Spec format:
{
  "size": "4:5",            # "4:5" = 1080x1350 (IG/FB feed, default) | "1:1" = 1080x1080 | "9:16" = 1080x1920
  "slides": [
    {"type": "cover",    "kicker": "SECURITY CAMERAS", "title": "5 mistakes ...", "subtitle": "optional"},
    {"type": "point",    "num": "1", "title": "Short heading", "body": "One or two sentences."},
    {"type": "question", "kicker": "YOUR TAKE", "title": "Wired or Wi-Fi cameras?", "options": ["Wired", "Wi-Fi"]},
    {"type": "fact",     "kicker": "QUICK TIP", "title": "Big statement", "body": "Supporting line."},
    {"type": "cta",      "title": "Free on-site estimate", "body": "Security cameras, Wi-Fi, AV, smart home."}
  ]
}
Every slide may also set "theme": "gradient" | "light" | "dark" to override its default background.
"""
import argparse
import json
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont

FONTS = Path(__file__).resolve().parent / "fonts"
HEAD_FONT = FONTS / "Outfit.ttf"
BODY_FONT = FONTS / "PlusJakartaSans.ttf"

# Brand colors from index.html :root
BLUE = (37, 99, 235)        # --accent #2563EB
CYAN = (6, 182, 212)        # --accent-secondary #06B6D4
INK = (15, 23, 42)          # --text-primary #0F172A
SLATE = (71, 85, 105)       # --text-secondary #475569
MUTED = (100, 116, 139)     # --text-muted #64748B
LIGHT_BG = (248, 250, 252)  # --bg-dark #F8FAFC
BORDER = (226, 232, 240)    # --border #E2E8F0
WHITE = (255, 255, 255)

SIZES = {"4:5": (1080, 1350), "1:1": (1080, 1080), "9:16": (1080, 1920)}
PHONE = "(747) 243-9142"
SITE = "sibernets.com"
BRAND = "SIBERNETS"
MARGIN = 96

DEFAULT_THEME = {"cover": "gradient", "point": "light", "question": "dark", "fact": "light", "cta": "gradient"}


def font(path, size, weight):
    f = ImageFont.truetype(str(path), size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def gradient(w, h):
    """Diagonal 135deg gradient BLUE -> CYAN, like --gradient-accent."""
    base = Image.new("RGB", (w, h), BLUE)
    vertical = Image.linear_gradient("L").resize((w, h))
    horizontal = Image.linear_gradient("L").rotate(90).transpose(Image.FLIP_LEFT_RIGHT).resize((w, h))
    mask = ImageChops.add(vertical, horizontal, scale=2.0)
    top = Image.new("RGB", (w, h), CYAN)
    return Image.composite(top, base, mask)


def wrap(draw, text, fnt, max_w):
    lines = []
    for para in str(text).split("\n"):
        words, line = para.split(), ""
        for word in words:
            test = f"{line} {word}".strip()
            if draw.textlength(test, font=fnt) <= max_w or not line:
                line = test
            else:
                lines.append(line)
                line = word
        lines.append(line)
    return lines


def fit(draw, text, path, weight, max_w, max_h, start, minimum, spacing=1.18):
    """Largest font size (start..minimum) whose wrapped text fits the box."""
    size = start
    while True:
        fnt = font(path, size, weight)
        lines = wrap(draw, text, fnt, max_w)
        height = int(len(lines) * size * spacing)
        if height <= max_h or size <= minimum:
            return fnt, lines, size, height
        size -= 4


def draw_lines(draw, xy, lines, fnt, size, fill, spacing=1.18):
    x, y = xy
    for line in lines:
        draw.text((x, y), line, font=fnt, fill=fill)
        y += int(size * spacing)
    return y


def chip(draw, xy, text, fg, bg):
    fnt = font(HEAD_FONT, 30, 600)
    x, y = xy
    tw = draw.textlength(text, font=fnt)
    draw.rounded_rectangle((x, y, x + tw + 44, y + 58), radius=29, fill=bg)
    draw.text((x + 22, y + 11), text, font=fnt, fill=fg)
    return y + 58


def footer(draw, w, h, idx, total, dark):
    color = WHITE if dark else INK
    sub = (220, 235, 255) if dark else MUTED
    draw.text((MARGIN, h - 120), BRAND, font=font(HEAD_FONT, 38, 800), fill=color)
    draw.text((MARGIN, h - 72), f"{SITE}  ·  {PHONE}", font=font(BODY_FONT, 26, 500), fill=sub)
    if total > 1:
        label = f"{idx}/{total}"
        fnt = font(HEAD_FONT, 30, 600)
        draw.text((w - MARGIN - draw.textlength(label, font=fnt), h - 108), label, font=fnt, fill=sub)


def background(theme, w, h):
    if theme == "gradient":
        return gradient(w, h), True
    if theme == "dark":
        return Image.new("RGB", (w, h), INK), True
    img = Image.new("RGB", (w, h), LIGHT_BG)
    ImageDraw.Draw(img).rectangle((0, 0, w, 14), fill=BLUE)
    return img, False


def render(slide, w, h, idx, total):
    stype = slide.get("type", "fact")
    img, dark = background(slide.get("theme", DEFAULT_THEME.get(stype, "light")), w, h)
    d = ImageDraw.Draw(img)
    text_c = WHITE if dark else INK
    sub_c = (226, 240, 255) if dark else SLATE
    box_w = w - 2 * MARGIN
    top = 150
    bottom_limit = h - 200

    kicker = slide.get("kicker")
    num = slide.get("num") if stype == "point" else None
    kicker_h = 58 + 56 if kicker else 0
    num_h = 200 if num is not None else 0

    if stype == "cta":
        title_start, title_min = 96, 56
    elif stype == "point":
        title_start, title_min = 92, 52
    else:
        title_start, title_min = 108, 56

    body = slide.get("body") or slide.get("subtitle")
    options = slide.get("options") or []
    opt_h = len(options) * 130
    content_top = top + kicker_h + num_h
    reserve = (320 if body else 0) + opt_h
    tf, tl, ts, th = fit(d, slide.get("title", ""), HEAD_FONT, 700, box_w,
                         max(bottom_limit - content_top - reserve, 200), title_start, title_min, 1.1)
    bf = bl = None
    bh = 0
    if body:
        bf, bl, bs, bh = fit(d, body, BODY_FONT, 500, box_w,
                             max(bottom_limit - content_top - th - 40 - opt_h, 120), 54, 32, 1.4)

    # Center point/fact/question blocks vertically; cover and cta stay top-aligned.
    block_h = kicker_h + num_h + th + (40 + bh if body else 0) + (40 + opt_h if options else 0)
    if stype in ("point", "fact", "question"):
        top = max(top, (bottom_limit + 60 - block_h) // 2)

    if kicker:
        top = chip(d, (MARGIN, top), kicker.upper(), BLUE if dark else WHITE, WHITE if dark else BLUE) + 56
    if num is not None:
        d.text((MARGIN - 6, top - 40), str(num), font=font(HEAD_FONT, 200, 800), fill=BLUE)
        top += num_h

    y = draw_lines(d, (MARGIN, top), tl, tf, ts, text_c, 1.1) + 40
    if body:
        y = draw_lines(d, (MARGIN, y), bl, bf, bs, sub_c, 1.4) + 40

    if options:
        of = font(HEAD_FONT, 44, 600)
        for i, opt in enumerate(options):
            label = f"{chr(65 + i)}   {opt}"
            fill = (30, 41, 59) if dark else WHITE
            d.rounded_rectangle((MARGIN, y, w - MARGIN, y + 104), radius=24, fill=fill,
                                outline=None if dark else BORDER, width=2)
            d.text((MARGIN + 36, y + 26), label, font=of, fill=text_c)
            y += 130

    if stype == "cta":
        pf = font(HEAD_FONT, 64, 800)
        d.text((MARGIN, max(y, h - 420)), PHONE, font=pf, fill=WHITE)
        d.text((MARGIN, max(y, h - 420) + 84), SITE, font=font(BODY_FONT, 40, 600), fill=(226, 240, 255))

    footer(d, w, h, idx, total, dark)
    return img


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--out")
    args = ap.parse_args()
    spec_path = Path(args.spec)
    spec = json.loads(spec_path.read_text())
    size = spec.get("size", "4:5")
    if size not in SIZES:
        sys.exit(f"unknown size {size}; use one of {list(SIZES)}")
    w, h = SIZES[size]
    slides = spec.get("slides") or []
    if not slides:
        sys.exit("spec has no slides")
    out = Path(args.out) if args.out else spec_path.parent
    out.mkdir(parents=True, exist_ok=True)
    for i, slide in enumerate(slides, 1):
        path = out / f"slide-{i:02d}.png"
        render(slide, w, h, i, len(slides)).save(path, optimize=True)
        print(path)


if __name__ == "__main__":
    main()
