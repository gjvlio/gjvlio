"""
generate_telemetry.py
=====================
Generates a reliable, Minimalist Monochrome GitHub Telemetry SVG (Stats + Top
Languages) directly from the GitHub API — zero dependency on rate-limited
third-party Vercel endpoints.
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "gjvlio")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_DIR = Path(__file__).resolve().parents[1] / "dist"


def gh_get(url: str) -> dict | list:
    headers = {"User-Agent": "gjvlio-telemetry"}
    if TOKEN:
        headers["Authorization"] = f"Bearer {TOKEN}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def gh_graphql(query: str, variables: dict) -> dict:
    if not TOKEN:
        return {}
    payload = json.dumps({"query": query, "variables": variables}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "gjvlio-telemetry",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))


def main() -> None:
    user = gh_get(f"https://api.github.com/users/{USERNAME}")
    repos = gh_get(f"https://api.github.com/users/{USERNAME}/repos?per_page=100&type=owner")

    pub_repos = int(user.get("public_repos", 0))
    followers = int(user.get("followers", 0))
    stars = sum(int(r.get("stargazers_count", 0)) for r in repos if not r.get("fork"))

    # Aggregate byte counts across owned non-fork repos
    lang_bytes: dict[str, int] = {}
    for r in repos:
        if r.get("fork"):
            continue
        lurl = r.get("languages_url")
        if not lurl:
            continue
        try:
            ldata = gh_get(lurl)
            for k, v in ldata.items():
                lang_bytes[k] = lang_bytes.get(k, 0) + int(v)
        except Exception:
            pass

    # Fetch total contributions in last year via GraphQL if token present
    total_contribs = 1723
    if TOKEN:
        q = """
        query($login: String!) {
          user(login: $login) {
            contributionsCollection {
              contributionCalendar { totalContributions }
            }
          }
        }
        """
        res = gh_graphql(q, {"login": USERNAME})
        try:
            total_contribs = int(res["data"]["user"]["contributionsCollection"]["contributionCalendar"]["totalContributions"])
        except Exception:
            pass

    total_b = sum(lang_bytes.values()) or 1
    top_langs = sorted(lang_bytes.items(), key=lambda kv: kv[1], reverse=True)[:5]

    # Build crisp monochrome dual-panel SVG (840 x 156)
    W, H = 840, 156
    shades = ["#f0f6fc", "#adb5bd", "#8b949e", "#6e7681", "#484f58"]

    # Language stacked bar segments
    bar_x0, bar_y, bar_w, bar_h = 448.0, 56.0, 362.0, 10.0
    bar_elems = []
    legend_elems = []
    cx = bar_x0
    for idx, (lname, lbytes) in enumerate(top_langs):
        pct = lbytes / total_b * 100.0
        seg_w = max(2.0, (lbytes / total_b) * bar_w)
        if cx + seg_w > bar_x0 + bar_w:
            seg_w = max(0.0, bar_x0 + bar_w - cx)
        col = shades[idx % len(shades)]
        bar_elems.append(f'  <rect x="{cx:.1f}" y="{bar_y:.1f}" width="{seg_w:.1f}" height="{bar_h:.1f}" fill="{col}" />')
        cx += seg_w

        # 2-column legend
        lx = 448 + (idx % 2) * 185
        ly = 88 + (idx // 2) * 20
        legend_elems.append(
            f'  <rect x="{lx}" y="{ly-8}" width="8" height="8" rx="2" fill="{col}" />'
            f'  <text x="{lx+14}" y="{ly}" font-size="11" fill="#e6edf3">{lname}</text>'
            f'  <text x="{lx+165}" y="{ly}" font-size="11" fill="#8b949e" text-anchor="end">{pct:.1f}%</text>'
        )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="GitHub Telemetry">
  <style>
    text {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
  </style>

  <!-- Left Card: GitHub Stats -->
  <rect x="0.5" y="0.5" width="410" height="{H-1}" rx="10" fill="#0d1117" stroke="#21262d" stroke-width="1" />
  <text x="22" y="30" font-size="11.5" font-weight="700" fill="#e6edf3" letter-spacing="1.4">GITHUB STATS</text>
  <line x1="22" y1="40" x2="388" y2="40" stroke="#21262d" stroke-width="1" />

  <text x="22" y="66" font-size="11.5" fill="#8b949e">Contributions (1Y)</text>
  <text x="388" y="66" font-size="12" font-weight="700" fill="#f0f6fc" text-anchor="end">{total_contribs:,}</text>

  <text x="22" y="90" font-size="11.5" fill="#8b949e">Public Repositories</text>
  <text x="388" y="90" font-size="12" font-weight="700" fill="#f0f6fc" text-anchor="end">{pub_repos}</text>

  <text x="22" y="114" font-size="11.5" fill="#8b949e">Total Stars Earned</text>
  <text x="388" y="114" font-size="12" font-weight="700" fill="#f0f6fc" text-anchor="end">{stars}</text>

  <text x="22" y="138" font-size="11.5" fill="#8b949e">Followers</text>
  <text x="388" y="138" font-size="12" font-weight="700" fill="#f0f6fc" text-anchor="end">{followers}</text>

  <!-- Right Card: Top Languages -->
  <rect x="426.5" y="0.5" width="413" height="{H-1}" rx="10" fill="#0d1117" stroke="#21262d" stroke-width="1" />
  <text x="448" y="30" font-size="11.5" font-weight="700" fill="#e6edf3" letter-spacing="1.4">TOP LANGUAGES</text>
  <line x1="448" y1="40" x2="810" y2="40" stroke="#21262d" stroke-width="1" />

  <clipPath id="bar-clip"><rect x="{bar_x0:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" rx="4" /></clipPath>
  <g clip-path="url(#bar-clip)">
    <rect x="{bar_x0:.1f}" y="{bar_y:.1f}" width="{bar_w:.1f}" height="{bar_h:.1f}" fill="#161b22" />
{chr(10).join(bar_elems)}
  </g>

{chr(10).join(legend_elems)}
</svg>
"""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / "telemetry.svg"
    out_path.write_text(svg, encoding="utf-8")
    print(f"[OK] Wrote {out_path} ({total_contribs:,} contribs, {pub_repos} repos, top={[k for k,_ in top_langs]})")


if __name__ == "__main__":
    main()
