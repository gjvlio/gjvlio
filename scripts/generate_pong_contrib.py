"""
generate_pong_contrib.py
========================
Generates a sleek Minimalist Monochrome animated Ping-Pong SVG played across
your real 52x7 GitHub contribution graph (GJVLIO vs BOT).

- In GitHub Actions: fetches live contribution data via GitHub GraphQL API
  using GITHUB_TOKEN.
- Locally (without GITHUB_TOKEN): generates a realistic preview grid so you
  can inspect the animation in a browser immediately.

Outputs:
  dist/contrib-pong-dark.svg
  dist/contrib-pong-light.svg
"""
from __future__ import annotations

import json
import math
import os
import random
import urllib.request
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USERNAME", "gjvlio")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT_DIR = Path(__file__).resolve().parents[1] / "dist"


def fetch_contributions(username: str, token: str) -> tuple[list[list[int]], int]:
    """Fetch 52x7 contribution levels (0..4) and total count via GitHub GraphQL API."""
    if not token:
        # Local preview fallback matching ~1,721 active contributions pattern
        rng = random.Random(42)
        grid = []
        for w in range(52):
            col = []
            for d in range(7):
                # Higher activity in spring-autumn months
                p = 0.62 if 18 <= w <= 45 else 0.16
                if rng.random() < p:
                    col.append(rng.choices([1, 2, 3, 4], weights=[45, 30, 17, 8])[0])
                else:
                    col.append(0)
            grid.append(col)
        return grid, 1721

    query = """
    query($login: String!) {
      user(login: $login) {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks {
              contributionDays {
                contributionCount
                contributionLevel
              }
            }
          }
        }
      }
    }
    """
    level_map = {
        "NONE": 0,
        "FIRST_QUARTILE": 1,
        "SECOND_QUARTILE": 2,
        "THIRD_QUARTILE": 3,
        "FOURTH_QUARTILE": 4,
    }
    payload = json.dumps({"query": query, "variables": {"login": username}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "User-Agent": "gjvlio-pong-contrib",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    total = int(cal["totalContributions"])
    weeks = cal["weeks"][-52:]
    grid: list[list[int]] = []
    for w in weeks:
        days = w["contributionDays"]
        col = [level_map.get(d["contributionLevel"], 0) for d in days]
        while len(col) < 7:
            col.append(0)
        grid.append(col[:7])
    while len(grid) < 52:
        grid.insert(0, [0] * 7)
    return grid, total


def simulate_pong(
    grid: list[list[int]],
    court_x0: float,
    court_y0: float,
    court_w: float,
    court_h: float,
    cell_step: float,
    n_steps: int = 240,
) -> tuple[list[tuple[float, float]], list[float], list[float], dict[tuple[int, int], list[float]]]:
    """
    Simulate a smooth Ping-Pong rally (left = GJVLIO, right = BOT) across the
    52x7 contribution court. Returns ball positions, left/right paddle Ys, and
    normalized hit timestamps [0..1] for each active contribution cell.
    """
    pad_h = 26.0
    ball_r = 4.2
    left_x = court_x0 + 12.0
    right_x = court_x0 + court_w - 12.0
    top_y = court_y0 + ball_r + 2.0
    bot_y = court_y0 + court_h - ball_r - 2.0

    # Start in center; choose velocity so path cleanly loops and sweeps the grid
    bx = court_x0 + court_w * 0.5
    by = court_y0 + court_h * 0.5
    vx = 8.4
    vy = 2.65

    ly = court_y0 + court_h * 0.5
    ry = court_y0 + court_h * 0.5

    ball_pts: list[tuple[float, float]] = []
    left_ys: list[float] = []
    right_ys: list[float] = []
    cell_hits: dict[tuple[int, int], list[float]] = {}

    grid_x0 = court_x0 + 26.0
    grid_y0 = court_y0 + 7.0

    for step in range(n_steps):
        t_norm = step / n_steps
        ball_pts.append((bx, by))

        # Smooth paddle tracking: player tracks when ball moves left, bot tracks when ball moves right
        target_l = by if vx < 0 else (court_y0 + court_h * 0.5 + math.sin(t_norm * 4 * math.pi) * 14.0)
        target_r = by if vx > 0 else (court_y0 + court_h * 0.5 + math.cos(t_norm * 4 * math.pi) * 14.0)
        ly += (target_l - ly) * 0.28
        ry += (target_r - ry) * 0.26
        ly = max(court_y0 + pad_h / 2 + 2, min(court_y0 + court_h - pad_h / 2 - 2, ly))
        ry = max(court_y0 + pad_h / 2 + 2, min(court_y0 + court_h - pad_h / 2 - 2, ry))
        left_ys.append(ly)
        right_ys.append(ry)

        # Check which contribution cell the ball currently overlaps
        col_i = int((bx - grid_x0) // cell_step)
        row_i = int((by - grid_y0) // cell_step)
        if 0 <= col_i < 52 and 0 <= row_i < 7 and grid[col_i][row_i] > 0:
            hits = cell_hits.setdefault((col_i, row_i), [])
            if not hits or (t_norm - hits[-1]) > 0.08:
                hits.append(t_norm)

        # Advance ball with clean wall & paddle bounces
        bx += vx
        by += vy
        if by <= top_y:
            by = top_y
            vy = abs(vy)
        elif by >= bot_y:
            by = bot_y
            vy = -abs(vy)

        if bx <= left_x + 4.0:
            bx = left_x + 4.0
            vx = abs(vx)
            # Subtle angle variation from paddle offset
            vy = max(-3.8, min(3.8, vy + (by - ly) * 0.05))
        elif bx >= right_x - 4.0:
            bx = right_x - 4.0
            vx = -abs(vx)
            vy = max(-3.8, min(3.8, vy + (by - ry) * 0.05))

    return ball_pts, left_ys, right_ys, cell_hits


def render_svg(grid: list[list[int]], total: int, dark: bool) -> str:
    W, H = 840, 176
    court_x0, court_y0 = 18.0, 42.0
    court_w, court_h = 804.0, 116.0
    cell_size = 11.0
    cell_gap = 3.5
    cell_step = cell_size + cell_gap  # 14.5 * 52 = 754px -> centered inside 804px court
    grid_x0 = court_x0 + 26.0
    grid_y0 = court_y0 + 7.0
    dur = 14.0  # seconds per seamless loop

    if dark:
        bg = "#0d1117"
        border = "#21262d"
        court_bg = "#0a0d12"
        court_line = "#21262d"
        text_main = "#e6edf3"
        text_muted = "#7d8590"
        paddle_l = "#f0f6fc"
        paddle_r = "#8b949e"
        ball_col = "#ffffff"
        hit_col = "#ffffff"
        # Minimalist Monochrome contribution ramp
        levels = ["#161b22", "#30363d", "#586069", "#8b949e", "#d0d7de"]
    else:
        bg = "#ffffff"
        border = "#d0d7de"
        court_bg = "#f6f8fa"
        court_line = "#d8dee4"
        text_main = "#1f2328"
        text_muted = "#656d76"
        paddle_l = "#1f2328"
        paddle_r = "#656d76"
        ball_col = "#1f2328"
        hit_col = "#0969da"
        levels = ["#ebedf0", "#c9d1d9", "#8b949e", "#484f58", "#1f2328"]

    ball_pts, left_ys, right_ys, cell_hits = simulate_pong(
        grid, court_x0, court_y0, court_w, court_h, cell_step, n_steps=220
    )

    # Downsample keyframes slightly for compact, super-smooth SVG size
    stride = 2
    pts = ball_pts[::stride] + [ball_pts[0]]
    lys = left_ys[::stride] + [left_ys[0]]
    rys = right_ys[::stride] + [right_ys[0]]
    n_k = len(pts)

    ball_kf = []
    lp_kf = []
    rp_kf = []
    for i in range(n_k):
        pct = i / (n_k - 1) * 100.0
        bx, by = pts[i]
        ball_kf.append(f"{pct:.2f}% {{ transform: translate({bx:.1f}px, {by:.1f}px); }}")
        lp_kf.append(f"{pct:.2f}% {{ transform: translate(0px, {lys[i] - 13.0:.1f}px); }}")
        rp_kf.append(f"{pct:.2f}% {{ transform: translate(0px, {rys[i] - 13.0:.1f}px); }}")

    css_lines = [
        f".ball {{ animation: ball-move {dur}s linear infinite; }}",
        f".paddle-l {{ animation: lp-move {dur}s linear infinite; }}",
        f".paddle-r {{ animation: rp-move {dur}s linear infinite; }}",
        "@keyframes ball-move { " + " ".join(ball_kf) + " }",
        "@keyframes lp-move { " + " ".join(lp_kf) + " }",
        "@keyframes rp-move { " + " ".join(rp_kf) + " }",
    ]

    rects = []
    hit_idx = 0
    for c in range(52):
        for r in range(7):
            lvl = grid[c][r]
            x = grid_x0 + c * cell_step
            y = grid_y0 + r * cell_step
            fill = levels[lvl]
            cls = ""
            if (c, r) in cell_hits:
                hit_idx += 1
                cname = f"h{hit_idx}"
                cls = f' class="{cname}"'
                # Build crisp pulse keyframes whenever the ball hits this cell
                kf_stops = ["0% { fill: " + fill + "; opacity: 1; }"]
                for t in cell_hits[(c, r)]:
                    p0 = max(0.5, t * 100.0 - 0.6)
                    p1 = min(98.5, t * 100.0 + 0.4)
                    p2 = min(99.5, t * 100.0 + 5.5)
                    kf_stops.append(f"{p0:.2f}% {{ fill: {fill}; opacity: 1; }}")
                    kf_stops.append(f"{p1:.2f}% {{ fill: {hit_col}; opacity: 1; }}")
                    kf_stops.append(f"{p2:.2f}% {{ fill: {fill}; opacity: 0.92; }}")
                kf_stops.append(f"100% {{ fill: {fill}; opacity: 1; }}")
                css_lines.append(f".{cname} {{ animation: k{hit_idx} {dur}s linear infinite; }}")
                css_lines.append(f"@keyframes k{hit_idx} {{ " + " ".join(kf_stops) + " }}")

            rects.append(
                f'    <rect x="{x:.1f}" y="{y:.1f}" width="{cell_size:.1f}" height="{cell_size:.1f}" rx="2.2" fill="{fill}"{cls}/>'
            )

    mid_x = court_x0 + court_w / 2.0
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="GitHub Contribution Pong">
  <style>
    text {{ font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace; }}
    {chr(10).join("    " + l for l in css_lines)}
  </style>

  <!-- Card Background -->
  <rect x="0.5" y="0.5" width="{W-1}" height="{H-1}" rx="10" fill="{bg}" stroke="{border}" stroke-width="1"/>

  <!-- Minimalist Monochrome Header HUD -->
  <text x="24" y="26" font-size="11.5" font-weight="700" fill="{text_main}" letter-spacing="1.5">{USERNAME.upper()}</text>
  <text x="{W/2:.1f}" y="26" font-size="10.5" fill="{text_muted}" text-anchor="middle" letter-spacing="1.2">CONTRIBUTION PONG  ·  {total:,} CONTRIBUTIONS</text>
  <text x="{W-24}" y="26" font-size="11.5" font-weight="700" fill="{text_muted}" text-anchor="end" letter-spacing="1.5">BOT</text>

  <!-- Pong Court -->
  <rect x="{court_x0:.1f}" y="{court_y0:.1f}" width="{court_w:.1f}" height="{court_h:.1f}" rx="6" fill="{court_bg}" stroke="{court_line}" stroke-width="1"/>
  <line x1="{mid_x:.1f}" y1="{court_y0 + 4:.1f}" x2="{mid_x:.1f}" y2="{court_y0 + court_h - 4:.1f}" stroke="{court_line}" stroke-width="1.2" stroke-dasharray="4 4"/>

  <!-- 52x7 Contribution Grid -->
  <g>
{chr(10).join(rects)}
  </g>

  <!-- Left Paddle (Player) -->
  <g class="paddle-l">
    <rect x="{court_x0 + 8:.1f}" y="0" width="4.5" height="26" rx="2.2" fill="{paddle_l}"/>
  </g>

  <!-- Right Paddle (Bot) -->
  <g class="paddle-r">
    <rect x="{court_x0 + court_w - 12.5:.1f}" y="0" width="4.5" height="26" rx="2.2" fill="{paddle_r}"/>
  </g>

  <!-- Ball -->
  <g class="ball">
    <circle cx="0" cy="0" r="4.2" fill="{ball_col}"/>
  </g>
</svg>
"""
    return svg


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    grid, total = fetch_contributions(USERNAME, TOKEN)

    dark_svg = render_svg(grid, total, dark=True)
    light_svg = render_svg(grid, total, dark=False)

    (OUT_DIR / "contrib-pong-dark.svg").write_text(dark_svg, encoding="utf-8")
    (OUT_DIR / "contrib-pong-light.svg").write_text(light_svg, encoding="utf-8")
    print(f"[OK] Generated Pong contribution SVGs for @{USERNAME} ({total:,} contributions) -> {OUT_DIR}")


if __name__ == "__main__":
    main()
