#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate assets/trophy.svg from live GitHub data.

Runs inside GitHub Actions (.github/workflows/trophy.yml) so the numbers on the
profile README never go stale. Requires no third-party packages.

Usage:
    GITHUB_TOKEN=... python scripts/gen_trophy.py
"""

import base64
import json
import os
import re
import sys
import urllib.error
import urllib.request

USER = "bilhaqschrodinger"
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "assets", "trophy.svg")
README = os.path.join(HERE, "..", "README.md")
FONTS_DIR = os.path.join(HERE, "..", "assets", "fonts")
FONT_FILES = [
    ("IBM Plex Sans", "100 700", "ibm-plex-sans-latin-var.woff2"),
    ("IBM Plex Mono", "700", "ibm-plex-mono-latin-700.woff2"),
]
TOKEN = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or ""

START = "<!-- LATEST-REPOS:START -->"
END = "<!-- LATEST-REPOS:END -->"
LATEST_COUNT = 6

# warna bar peringkat 1..7, sama seperti desain awal
BAR = ["b1", "b2", "b3", "b4", "b5", "b6", "b7"]
BEAD = ["r1", "r2", "r3", "r4", "r5", "r6", "r7"]

BASE = 32.0      # x awal bar
BAR_W = 936.0
BAR_H = 26.0
BAR_Y = 250.0
BAR_R = 13.0


def api(url):
    req = urllib.request.Request(
        url,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{USER}-trophy-generator",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    if TOKEN:
        req.add_header("Authorization", f"Bearer {TOKEN}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def list_repos():
    page = 1
    out = []
    while True:
        chunk = api(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}&type=owner")
        out.extend(chunk)
        if len(chunk) < 100:
            break
        page += 1
    return [r for r in out if not r.get("fork")]


def language_bytes(repos):
    total = {}
    for repo in repos:
        try:
            langs = api(repo["languages_url"])
        except urllib.error.HTTPError:
            langs = {repo["language"]: 1} if repo.get("language") else {}
        for name, size in langs.items():
            total[name] = total.get(name, 0) + size
    return total


def shares(total, keep=7):
    """Kembalikan [(nama, persen)] maksimal `keep` entri, sisanya jadi Other."""
    grand = sum(total.values())
    if not grand:
        return []
    ranked = sorted(total.items(), key=lambda kv: kv[1], reverse=True)
    top, rest = ranked[: keep - 1], ranked[keep - 1:]
    items = [(n, v / grand * 100) for n, v in top]
    if rest:
        items.append(("Other", sum(v for _, v in rest) / grand * 100))
    items = [(n, round(p, 1)) for n, p in items]
    # rapikan pembulatan supaya jumlahnya pas 100.0
    drift = round(100.0 - sum(p for _, p in items), 1)
    if items and drift:
        n, p = items[0]
        items[0] = (n, round(p + drift, 1))
    return items


def esc(text):
    return (text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def font_css():
    """Sisipkan IBM Plex (Sans + Mono) sebagai data URI agar SVG mandiri."""
    rules = []
    for family, weight, filename in FONT_FILES:
        path = os.path.join(FONTS_DIR, filename)
        if not os.path.exists(path):
            continue
        with open(path, "rb") as fh:
            b64 = base64.b64encode(fh.read()).decode("ascii")
        rules.append(
            f"@font-face{{font-family:'{family}';font-style:normal;font-weight:{weight};"
            f"src:url(data:font/woff2;base64,{b64}) format('woff2');}}"
        )
    return f"<style>{''.join(rules)}</style>" if rules else ""


def build(repos_count, stars, followers, languages):
    primary = len(languages)
    items = shares(languages)
    aria = (
        f"GitHub achievements for {USER}: {repos_count} repositories, "
        f"{stars} stars, {followers} followers, {primary} primary languages"
    )

    parts = []
    add = parts.append

    add(
        f'<svg width="1000" height="392" viewBox="0 0 1000 392" fill="none" '
        f'xmlns="http://www.w3.org/2000/svg" role="img" aria-label="{esc(aria)}">'
    )
    add(_DEFS)
    add(font_css())
    add('<rect x="1" y="1" width="998" height="390" rx="18" fill="#0D1117" stroke="#3A2748"/>')
    add('<rect x="1" y="1" width="998" height="390" rx="18" fill="url(#glow)"/>')
    add(_HEADER)

    cards = [
        (32, repos_count, "REPOSITORIES", 1.6),
        (270, stars, "STARS EARNED", 1.6),
        (508, followers, "FOLLOWERS", 1.6),
        (746, primary, "PRIMARY LANGUAGES", 1.2),
    ]
    for x, value, label, spacing in cards:
        add(_card(x, value, label, spacing))

    add(f'<text x="32" y="236" fill="#8B949E" font-family="\'IBM Plex Mono\', Consolas, monospace" '
        f'font-size="11" font-weight="700" letter-spacing="4">LANGUAGE DISTRIBUTION</text>')
    add(f'<text x="968" y="236" text-anchor="end" fill="#6B7280" '
        f'font-family="\'IBM Plex Sans\', \'Segoe UI\', Arial, sans-serif" font-size="11">'
        f'across {repos_count} public repositories</text>')

    # bar
    add('<rect x="32" y="259" width="936" height="26" rx="13" fill="#000000" opacity="0.55" filter="url(#soft)"/>')
    add('<rect x="32" y="255" width="936" height="26" rx="13" fill="#000000" opacity="0.4"/>')
    add('<g clip-path="url(#barClip)">')

    cursor = BASE
    edges = []
    for idx, (name, pct) in enumerate(items):
        width = BAR_W * pct / 100.0
        add(f'<rect x="{cursor:.1f}" y="{BAR_Y:.0f}" width="{width:.1f}" height="{BAR_H:.0f}" fill="url(#{BAR[idx % 7]})"/>')
        cursor += width
        edges.append(cursor)

    for edge in edges[:-1]:
        add(f'<rect x="{edge - 1:.1f}" y="{BAR_Y:.0f}" width="2" height="{BAR_H:.0f}" fill="#0D1117" opacity="0.75"/>')

    add('<rect x="32" y="250" width="936" height="26" fill="url(#gloss)"/>')
    add('<rect x="32" y="250" width="936" height="26" fill="url(#shade)"/>')
    add('<rect x="-160" y="246" width="110" height="34" fill="url(#shine)" opacity="0.5">'
        '<animate attributeName="x" values="-160;1010" dur="4.5s" repeatCount="indefinite"/></rect>')
    add('</g>')
    add('<rect x="32" y="250" width="936" height="26" rx="13" fill="none" stroke="#FFFFFF" stroke-opacity="0.12"/>')

    # legend: 4 kolom x 2 baris
    cols = [38, 276, 514, 752]
    rows = [300, 330]
    for i, (name, pct) in enumerate(items):
        cx = cols[i % 4]
        cy = rows[i // 4]
        add(f'<circle cx="{cx}" cy="{cy}" r="5.5" fill="url(#{BEAD[i % 7]})"/>')
        add(f'<text x="{cx + 14}" y="{cy + 4}" fill="#C9D1D9" '
            f'font-family="\'IBM Plex Sans\', \'Segoe UI\', Arial, sans-serif" font-size="12">'
            f'{esc(name)} <tspan fill="#8B949E">{pct:.1f}%</tspan></text>')

    add('<text x="500" y="370" text-anchor="middle" fill="#4B5563" '
        'font-family="\'IBM Plex Mono\', Consolas, monospace" font-weight="700" font-size="10" letter-spacing="2">'
        'PROFILE README · CYBER SECURITY ANALYST</text>')
    add('</svg>')
    return "\n".join(parts) + "\n"


def _card(x, value, label, spacing):
    icon_cx = x + 38
    star = (
        f"{icon_cx},{131} {icon_cx + 3.05},{139.4} {icon_cx + 12.1},{139.4} "
        f"{icon_cx + 4.8},{144.7} {icon_cx + 7.5},{153.4} {icon_cx},{148.4} "
        f"{icon_cx - 7.5},{153.4} {icon_cx - 4.8},{144.7} {icon_cx - 12.1},{139.4} "
        f"{icon_cx - 3.05},{139.4}"
    )
    num_x = x + 70
    return (
        f'<g>\n'
        f'    <rect x="{x}" y="88" width="222" height="110" rx="14" fill="#0F0F14" stroke="#3A2748"/>\n'
        f'    <circle cx="{icon_cx}" cy="143" r="22" fill="none" stroke="url(#gold)" stroke-width="2" opacity="0.85"/>\n'
        f'    <polygon points="{star}" fill="url(#gold)"/>\n'
        f'    <text x="{num_x}" y="148" fill="url(#gold)" font-family="\'IBM Plex Sans\', \'Segoe UI\', Arial, sans-serif" '
        f'font-size="32" font-weight="700">{value}</text>\n'
        f'    <text x="{num_x + 1}" y="170" fill="#A3A3A3" font-family="\'IBM Plex Mono\', Consolas, monospace" '
        f'font-size="10.5" font-weight="700" letter-spacing="{spacing}">{label}</text>\n'
        f'  </g>'
    )


_DEFS = """  <defs>
    <linearGradient id="gold" x1="0" y1="0" x2="1" y2="1">
      <stop stop-color="#FFD1DC"/>
      <stop offset="0.35" stop-color="#F75C7E"/>
      <stop offset="0.7" stop-color="#C026D3"/>
      <stop offset="1" stop-color="#7C3AED"/>
    </linearGradient>
    <linearGradient id="goldLine" x1="32" y1="0" x2="968" y2="0" gradientUnits="userSpaceOnUse">
      <stop stop-color="#38BDF8" stop-opacity="0"/>
      <stop offset="0.35" stop-color="#F75C7E" stop-opacity="0.55"/>
      <stop offset="0.65" stop-color="#A855F7" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#38BDF8" stop-opacity="0"/>
    </linearGradient>
    <radialGradient id="glow" cx="0" cy="0" r="1" gradientUnits="userSpaceOnUse" gradientTransform="translate(500 0) rotate(90) scale(420 500)">
      <stop stop-color="#F75C7E" stop-opacity="0.12"/>
      <stop offset="1" stop-color="#F75C7E" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="b1" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#FFD1DC"/><stop offset="0.42" stop-color="#F75C7E"/><stop offset="1" stop-color="#9F1239"/>
    </linearGradient>
    <linearGradient id="b2" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#A5F3FC"/><stop offset="0.42" stop-color="#38BDF8"/><stop offset="1" stop-color="#075985"/>
    </linearGradient>
    <linearGradient id="b3" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#DDD6FE"/><stop offset="0.42" stop-color="#A855F7"/><stop offset="1" stop-color="#5B21B6"/>
    </linearGradient>
    <linearGradient id="b4" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#F5D0FE"/><stop offset="0.42" stop-color="#E879F9"/><stop offset="1" stop-color="#86198F"/>
    </linearGradient>
    <linearGradient id="b5" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#A7F3D0"/><stop offset="0.42" stop-color="#34D399"/><stop offset="1" stop-color="#065F46"/>
    </linearGradient>
    <linearGradient id="b6" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#FDE68A"/><stop offset="0.42" stop-color="#FBBF24"/><stop offset="1" stop-color="#92400E"/>
    </linearGradient>
    <linearGradient id="b7" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#E2E8F0"/><stop offset="0.42" stop-color="#94A3B8"/><stop offset="1" stop-color="#475569"/>
    </linearGradient>

    <radialGradient id="r1" cx="35%" cy="30%" r="75%">
      <stop stop-color="#FFF0F4"/><stop offset="0.45" stop-color="#F75C7E"/><stop offset="1" stop-color="#8A1730"/>
    </radialGradient>
    <radialGradient id="r2" cx="35%" cy="30%" r="75%">
      <stop stop-color="#E0FBFF"/><stop offset="0.45" stop-color="#38BDF8"/><stop offset="1" stop-color="#0B4A6F"/>
    </radialGradient>
    <radialGradient id="r3" cx="35%" cy="30%" r="75%">
      <stop stop-color="#F1E9FE"/><stop offset="0.45" stop-color="#A855F7"/><stop offset="1" stop-color="#4C1D95"/>
    </radialGradient>
    <radialGradient id="r4" cx="35%" cy="30%" r="75%">
      <stop stop-color="#FCE7FE"/><stop offset="0.45" stop-color="#E879F9"/><stop offset="1" stop-color="#701A75"/>
    </radialGradient>
    <radialGradient id="r5" cx="35%" cy="30%" r="75%">
      <stop stop-color="#D1FAE5"/><stop offset="0.45" stop-color="#34D399"/><stop offset="1" stop-color="#064E3B"/>
    </radialGradient>
    <radialGradient id="r6" cx="35%" cy="30%" r="75%">
      <stop stop-color="#FEF3C7"/><stop offset="0.45" stop-color="#FBBF24"/><stop offset="1" stop-color="#78350F"/>
    </radialGradient>
    <radialGradient id="r7" cx="35%" cy="30%" r="75%">
      <stop stop-color="#F1F5F9"/><stop offset="0.45" stop-color="#94A3B8"/><stop offset="1" stop-color="#334155"/>
    </radialGradient>

    <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#FFFFFF" stop-opacity="0.42"/>
      <stop offset="0.45" stop-color="#FFFFFF" stop-opacity="0.08"/>
      <stop offset="0.55" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>
    <linearGradient id="shade" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0.55" stop-color="#000000" stop-opacity="0"/>
      <stop offset="1" stop-color="#000000" stop-opacity="0.28"/>
    </linearGradient>
    <linearGradient id="shine" x1="0" y1="0" x2="1" y2="0">
      <stop stop-color="#FFFFFF" stop-opacity="0"/>
      <stop offset="0.5" stop-color="#FFFFFF" stop-opacity="0.55"/>
      <stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
    </linearGradient>

    <filter id="soft" x="-10%" y="-120%" width="120%" height="340%">
      <feGaussianBlur stdDeviation="6"/>
    </filter>

    <clipPath id="barClip">
      <rect x="32" y="250" width="936" height="26" rx="13"/>
    </clipPath>
  </defs>"""

_HEADER = """  <text x="32" y="50" fill="#F75C7E" font-family="'IBM Plex Mono', Consolas, monospace" font-size="13" font-weight="700" letter-spacing="6">NEON ACHIEVEMENTS</text>
  <text x="968" y="50" text-anchor="end" fill="#6B7280" font-family="'IBM Plex Mono', Consolas, monospace" font-size="12" font-weight="700">@bilhaqschrodinger</text>
  <rect x="32" y="66" width="936" height="1" fill="url(#goldLine)"/>"""


MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def _month_year(stamp):
    # 2026-12-16T06:37:10Z -> "Dec 16, 2026"
    try:
        date = stamp[:10].split("-")
        return f"{MONTHS[int(date[1]) - 1]} {int(date[2])}, {date[0]}"
    except (ValueError, IndexError):
        return stamp[:10]


def build_latest_block(repos, readme_text):
    """Daftar repo terbaru yang belum dipromosikan di tabel Featured work."""
    outside = readme_text.split(START)[0] + readme_text.split(END)[-1]
    promoted = set(re.findall(rf"github\.com/{USER}/([A-Za-z0-9._-]+)", outside))
    promoted.add(USER)  # repo profil sendiri tidak perlu dipamerkan

    fresh = [r for r in repos if r["name"] not in promoted]
    fresh.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)

    if not fresh:
        return "_Semua repository sudah tampil di bagian Featured work._"

    lines = []
    for repo in fresh[:LATEST_COUNT]:
        bits = [_month_year(repo.get("pushed_at") or "")]
        if repo.get("language"):
            bits.append(f"`{repo['language']}`")
        if repo.get("stargazers_count"):
            bits.append(f"{repo['stargazers_count']}★")
        desc = (repo.get("description") or "").strip().rstrip(".")
        head = f"**[{repo['name']}]({repo['html_url']})**"
        if desc:
            lines.append(f"- {head} — {desc} · " + " · ".join(bits))
        else:
            lines.append(f"- {head} · " + " · ".join(bits))
    return "\n".join(lines)


def patch_readme(repos):
    if not os.path.exists(README):
        return False
    text = open(README, encoding="utf-8").read()
    if START not in text or END not in text:
        print("README tidak punya penanda LATEST-REPOS, dilewati.")
        return False

    block = build_latest_block(repos, text)
    head, rest = text.split(START, 1)
    tail = rest.split(END, 1)[1]
    new_text = f"{head}{START}\n{block}\n{END}{tail}"

    # jaga-jaga: kalau penanda pernah tertulis dobel, sisakan satu blok saja
    while new_text.count(START) > 1:
        first = new_text.find(START)
        second = new_text.find(START, first + len(START))
        new_text = new_text[:second] + new_text[second:].replace(START, "", 1)

    if new_text == text:
        print("README sudah paling baru.")
        return False
    open(README, "w", encoding="utf-8", newline="\n").write(new_text)
    print("README diperbarui: daftar repository terbaru.")
    return True


def main():
    try:
        user = api(f"https://api.github.com/users/{USER}")
        repos = list_repos()
    except urllib.error.HTTPError as exc:
        print(f"GitHub API error: {exc.code} {exc.reason}", file=sys.stderr)
        return 1

    stars = sum(r.get("stargazers_count", 0) for r in repos)
    followers = user.get("followers", 0)
    languages = language_bytes(repos)

    svg = build(len(repos), stars, followers, languages)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(svg)
    print(f"wrote {OUT}: {len(repos)} repos, {stars} stars, {followers} followers, "
          f"{len(languages)} languages -> {len(svg)} bytes")

    patch_readme(repos)
    return 0


if __name__ == "__main__":
    sys.exit(main())
