#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate assets/headings/*.svg (IBM Plex Sans section headings).

Dev-only helper; requires fonttools + brotli + pillow:
    pip install fonttools brotli pillow
    python scripts/gen_headings.py

The subsetted font and generated SVGs are committed, so GitHub Actions
never needs to run this script.
"""

import base64
import io
import os
import urllib.request
from xml.sax.saxutils import escape

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "..", "assets")
FONTS = os.path.join(ASSETS, "fonts")
OUT = os.path.join(ASSETS, "headings")

SOURCE = os.path.join(FONTS, "ibm-plex-sans-latin-var.woff2")
SUBSET = os.path.join(FONTS, "ibm-plex-sans-headings.woff2")

ICONS = "https://raw.githubusercontent.com/Mayur-Pagote/README_Design_Kit/main/public/Assets/"
HEADINGS = [
    ("about-me", "About me", None),
    ("featured-work", "Featured work", ICONS + "Rocket.png"),
    ("latest-repositories", "Latest repositories", None),
    ("ctf-writeups", "CTF write-ups", ICONS + "Bug.png"),
    ("tech-stack", "Tech stack", None),
    ("contribution-graph", "Contribution graph", None),
    ("terminal-dashboard", "Terminal dashboard", None),
    ("trophy-cabinet", "Trophy cabinet & stats", None),
    ("contribution-snake", "Contribution snake", None),
    ("lets-connect", "Let's connect", ICONS + "Hand%20Waving.gif"),
]

FONT_SIZE = 28
HEIGHT = 44
BAR_W = 4
ICON = 26
GAP = 16
ICON_GAP = 10
PAD_R = 10


def make_subset(chars):
    options = subset.Options()
    options.layout_features = ["kern", "liga"]
    options.desubroutinize = False
    font = subset.load_font(SOURCE, options)
    subsetter = subset.Subsetter(options)
    subsetter.populate(text=chars)
    subsetter.subset(font)
    static = instantiateVariableFont(font, {"wght": 700})
    static.flavor = "woff2"
    static.save(SUBSET)
    return TTFont(SUBSET)


def text_width(font, text):
    cmap = font.getBestCmap()
    hmtx = font["hmtx"].metrics
    total = 0
    for ch in text:
        glyph = cmap.get(ord(ch))
        if glyph:
            total += hmtx[glyph][0]
    return total * FONT_SIZE / font["head"].unitsPerEm


def fetch_data_uri(url):
    req = urllib.request.Request(url, headers={"User-Agent": "bilhaqschrodinger-headings"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = resp.read()
        ctype = resp.headers.get_content_type()
    if ctype != "image/gif":
        # ikon PNG sumber 256px (~1 MB), perkecil ke 2x ukuran tampil (26px)
        img = Image.open(io.BytesIO(data)).convert("RGBA").resize((64, 64), Image.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        data = buf.getvalue()
        ctype = "image/png"
    return f"data:{ctype};base64,{base64.b64encode(data).decode('ascii')}"


def main():
    # hanya karakter yang dipakai heading saat ini
    charset = "".join(sorted(set("".join(label for _, label, _ in HEADINGS))))
    font = make_subset(charset)
    b64 = base64.b64encode(open(SUBSET, "rb").read()).decode("ascii")
    font_face = (
        "@font-face{font-family:'IBM Plex Sans';font-style:normal;font-weight:700;"
        f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
    )

    os.makedirs(OUT, exist_ok=True)
    for slug, label, icon_url in HEADINGS:
        tw = text_width(font, label)
        lead = ICON + ICON_GAP if icon_url else BAR_W + GAP
        width = int(lead + tw + PAD_R + 1)
        lead_svg = (
            f'  <image x="0" y="9" width="{ICON}" height="{ICON}" '
            f'href="{fetch_data_uri(icon_url)}"/>\n'
            if icon_url
            else (
                f'  <rect x="0" y="8" width="{BAR_W}" height="28" rx="2" fill="url(#neon)"/>\n'
            )
        )
        svg = (
            f'<svg width="{width}" height="{HEIGHT}" viewBox="0 0 {width} {HEIGHT}" fill="none" '
            f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{escape(label)}">\n'
            f'  <defs>\n'
            f'    <linearGradient id="neon" x1="0" y1="0" x2="1" y2="1">\n'
            f'      <stop stop-color="#F75C7E"/>\n'
            f'      <stop offset="0.55" stop-color="#C026D3"/>\n'
            f'      <stop offset="1" stop-color="#7C3AED"/>\n'
            f'    </linearGradient>\n'
            f'  </defs>\n'
            f'  <style>{font_face}</style>\n'
            f'{lead_svg}'
            f'  <text x="{lead}" y="30" fill="#F75C7E" '
            f'font-family="\'IBM Plex Sans\', \'Segoe UI\', Arial, sans-serif" '
            f'font-size="{FONT_SIZE}" font-weight="700">{escape(label)}</text>\n'
            f'</svg>\n'
        )
        path = os.path.join(OUT, slug + ".svg")
        io.open(path, "w", encoding="utf-8", newline="\n").write(svg)
        print(f"{slug}: {width}x{HEIGHT} ({len(svg)} bytes)")


if __name__ == "__main__":
    main()
