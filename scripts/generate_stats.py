"""Generate assets/stats.svg for the profile README from the public GitHub API.

Runs locally (anonymous, rate-limited) or in GitHub Actions (GITHUB_TOKEN).
No third-party dependencies: standard library only.
"""
import json
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "GOPAL715")
OUT = Path(__file__).resolve().parent.parent / "assets" / "stats.svg"

BG = "#0c0f0e"
BORDER = "#2a322b"
ACCENT = "#f0a13c"
TEAL = "#3ec6a7"
TEXT = "#ede9e2"
MUTED = "#a9a79f"
LANG_COLORS = {
    "Java": "#ed8b00", "TypeScript": "#3178c6", "JavaScript": "#e8d44d",
    "HTML": "#e34c26", "CSS": "#a074c4", "Python": "#3572a5",
    "Shell": "#89e051", "Vue": "#41b883", "SCSS": "#c6538c",
}
FONT = "Segoe UI, Helvetica, Arial, sans-serif"


def fetch_json(url):
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "profile-stats"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fmt_date(iso):
    dt = datetime.strptime(iso, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    return f"{months[dt.month - 1]} {dt.day}, {dt.year}"


def main():
    user = fetch_json(f"https://api.github.com/users/{USER}")
    repos = []
    page = 1
    while True:
        batch = fetch_json(f"https://api.github.com/users/{USER}/repos?per_page=100&page={page}")
        if not batch:
            break
        repos.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    own = [r for r in repos if not r.get("fork")]
    latest = max(own, key=lambda r: r["pushed_at"])

    lang_bytes = {}
    for r in own:
        try:
            langs = fetch_json(r["languages_url"])
        except Exception:
            langs = {}
        for name, size in (langs or {}).items():
            lang_bytes[name] = lang_bytes.get(name, 0) + size
    total_lang = sum(lang_bytes.values()) or 1
    top_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:6]

    live_demos = sum(1 for r in own if r.get("homepage") and r["name"] != USER)
    top_lang = top_langs[0] if top_langs else ("n/a", 0)
    rows = [
        ("Public repositories", str(user.get("public_repos", len(own)))),
        ("Live demos shipped", str(live_demos)),
        ("Latest push", f"{latest['name']} · {fmt_date(latest['pushed_at'])}"),
        ("Top language", f"{top_lang[0]} ({round(100 * top_lang[1] / total_lang)}%)" if top_langs else "n/a"),
        ("On GitHub since", fmt_date(user["created_at"]) if user.get("created_at") else "n/a"),
    ]

    parts = []
    parts.append('<svg xmlns="http://www.w3.org/2000/svg" width="660" height="264" viewBox="0 0 660 264" role="img" aria-label="GitHub statistics for Gopal Gudipati">')
    parts.append(f'<rect x="1" y="1" width="658" height="262" rx="12" fill="{BG}" stroke="{BORDER}" stroke-width="2"/>')
    parts.append(f'<text x="24" y="38" font-family="{FONT}" font-size="17" font-weight="700" fill="{ACCENT}">Gopal Gudipati: GitHub stats</text>')
    parts.append(f'<line x1="330" y1="58" x2="330" y2="248" stroke="{BORDER}" stroke-width="1"/>')

    # Left column: stacked label/value rows so long values (repo names, dates)
    # can never cross the divider into the languages panel.
    y = 74
    for label, value in rows:
        parts.append(f'<text x="24" y="{y}" font-family="{FONT}" font-size="11" font-weight="600" letter-spacing="1" fill="{MUTED}">{escape(label.upper())}</text>')
        parts.append(f'<text x="24" y="{y + 20}" font-family="{FONT}" font-size="14.5" font-weight="600" fill="{TEXT}">{escape(value)}</text>')
        y += 38

    # Right column: language bar (normalized to the top-6 total) + legend.
    parts.append(f'<text x="354" y="72" font-family="{FONT}" font-size="12" font-weight="700" letter-spacing="1" fill="{TEAL}">TOP LANGUAGES</text>')
    bar_x, bar_w = 354, 282
    top_total = sum(size for _, size in top_langs) or 1
    widths = [max(4, round(bar_w * size / top_total)) for _, size in top_langs]
    if widths:
        widths[-1] += bar_w - sum(widths)
    cursor = bar_x
    for (name, size), seg_w in zip(top_langs, widths):
        if seg_w <= 0:
            continue
        color = LANG_COLORS.get(name, "#8b949e")
        parts.append(f'<rect x="{cursor}" y="84" width="{seg_w}" height="12" fill="{color}"/>')
        cursor += seg_w

    ly = 124
    for idx, (name, size) in enumerate(top_langs):
        col_x = 354 if idx < 3 else 502
        row_y = ly + (idx % 3) * 30
        pct = round(100 * size / total_lang, 1)
        color = LANG_COLORS.get(name, "#8b949e")
        parts.append(f'<circle cx="{col_x + 5}" cy="{row_y - 4}" r="5" fill="{color}"/>')
        parts.append(
            f'<text x="{col_x + 16}" y="{row_y}" font-family="{FONT}" font-size="12.5" fill="{TEXT}">'
            f'{escape(name)} <tspan fill="{MUTED}">{pct}%</tspan></text>'
        )

    parts.append(f'<text x="354" y="232" font-family="{FONT}" font-size="10.5" fill="{MUTED}">Generated daily by GitHub Actions</text>')
    parts.append("</svg>")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(parts), encoding="utf-8")
    print(f"wrote {OUT}")
    print("repos:", len(own), "live demos:", live_demos, "top:", top_langs[:3])


if __name__ == "__main__":
    main()
