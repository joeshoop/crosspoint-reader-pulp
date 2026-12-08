"""Build a year of daily sleep-screen images from xkcd for CrossPoint's Daily mode.

xkcd is licensed CC BY-NC 2.5 (https://xkcd.com/license.html): personal,
non-commercial use with credit. Every image carries a credit line.

Usage: python -I xkcd_daily.py <cache_dir> <out_dir> [--seed N] [--width 528 --height 792]
Writes <out_dir>/daily/MM-DD.bmp for all 366 days plus <out_dir>/manifest.csv.
"""

import argparse
import csv
import datetime as dt
import json
import random
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

UA = {"User-Agent": "daily-comics-script/1.0"}
# Interactive, animated or otherwise unprintable comics.
SKIP = {404, 1037, 1110, 1190, 1193, 1331, 1335, 1350, 1416, 1446, 1506, 1525, 1608, 1663, 2067, 2198, 2288, 2445, 2601, 2765}
MIN_SCALE = 0.55  # below this, xkcd's lettering gets too small to read
MAX_SCALE = 1.25
MARGIN = 16
FONT_PATH = "/System/Library/Fonts/HelveticaNeue.ttc"


def fetch(url, dest):
    if dest.exists():
        return dest.read_bytes()
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=20) as r:
        data = r.read()
    dest.write_bytes(data)
    time.sleep(0.25)  # be polite to xkcd.com
    return data


def comic_info(n, cache):
    data = fetch(f"https://xkcd.com/{n}/info.0.json", cache / f"{n}.json")
    return json.loads(data)


def wrap(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        trial = f"{line} {word}".strip()
        if draw.textlength(trial, font=font) <= width:
            line = trial
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def layout(comic, info, W, H, fonts):
    """Return the finished page, or None if the comic can't be shown legibly."""
    alt_font, credit_font = fonts
    probe = ImageDraw.Draw(Image.new("L", (1, 1)))
    inner = W - 2 * MARGIN
    credit = f"xkcd #{info['num']} “{info['safe_title']}” · xkcd.com · CC BY-NC 2.5"
    credit_h = 18
    alt_lines = wrap(probe, info.get("alt", ""), alt_font, inner)
    alt_h = len(alt_lines) * 19 + 10 if alt_lines else 0

    for with_alt in (True, False):
        avail_h = H - 2 * MARGIN - credit_h - 8 - (alt_h if with_alt else 0)
        scale = min(inner / comic.width, avail_h / comic.height, MAX_SCALE)
        if scale >= MIN_SCALE:
            break
    else:
        return None

    cw, ch = round(comic.width * scale), round(comic.height * scale)
    block_h = ch + (alt_h if with_alt else 0)
    page = Image.new("L", (W, H), 255)
    top = MARGIN + max(0, (H - 2 * MARGIN - credit_h - 8 - block_h) // 2)
    page.paste(comic.resize((cw, ch), Image.LANCZOS), ((W - cw) // 2, top))

    draw = ImageDraw.Draw(page)
    y = top + ch + 10
    if with_alt:
        for line in alt_lines:
            draw.text((MARGIN, y), line, font=alt_font, fill=40)
            y += 19
    while draw.textlength(credit, font=credit_font) > inner and len(credit) > 20:
        credit = credit[:-2]
    draw.text((W // 2, H - MARGIN), credit, font=credit_font, fill=90, anchor="ms")
    return page


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cache", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--seed", type=int, default=74)
    ap.add_argument("--width", type=int, default=528)
    ap.add_argument("--height", type=int, default=792)
    a = ap.parse_args()

    (a.cache / "img").mkdir(parents=True, exist_ok=True)
    daily = a.out / "daily"
    daily.mkdir(parents=True, exist_ok=True)
    fonts = (ImageFont.truetype(FONT_PATH, 15), ImageFont.truetype(FONT_PATH, 12))

    latest = json.loads(urllib.request.urlopen(urllib.request.Request("https://xkcd.com/info.0.json", headers=UA), timeout=20).read())["num"]
    order = [n for n in range(1, latest + 1) if n not in SKIP]
    random.Random(a.seed).shuffle(order)

    days = [dt.date(2028, 1, 1) + dt.timedelta(d) for d in range(366)]  # leap year: includes 02-29
    rows, skipped = [], 0
    for n in order:
        if len(rows) == len(days):
            break
        try:
            info = comic_info(n, a.cache)
            if info.get("extra_parts") or not info.get("img", "").startswith("https://imgs.xkcd.com/comics/"):
                skipped += 1
                continue
            raw = a.cache / "img" / Path(info["img"]).name
            fetch(info["img"], raw)
            with Image.open(raw) as im:
                im.seek(0)
                comic = im.convert("L")
        except (urllib.error.URLError, OSError, ValueError, KeyError) as e:
            print(f"#{n}: skipped ({e})", file=sys.stderr)
            skipped += 1
            continue
        page = layout(comic, info, a.width, a.height, fonts)
        if page is None:
            skipped += 1
            continue
        day = days[len(rows)]
        name = f"{day:%m-%d}.bmp"
        page.convert("RGB").save(daily / name, "BMP")  # 24-bit uncompressed
        rows.append((f"{day:%m-%d}", n, info["safe_title"]))
        print(f"{name}  #{n}  {info['safe_title']}")

    with open(a.out / "manifest.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["date", "xkcd", "title"])
        w.writerows(rows)
    print(f"\n{len(rows)} days written, {skipped} comics skipped", file=sys.stderr)
    return 0 if len(rows) == len(days) else 1


if __name__ == "__main__":
    sys.exit(main())
