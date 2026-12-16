"""Auto-update banner.svg live counters and render watermark-free animated Space Shooter activity.svg."""

from __future__ import annotations

import json
import os
import re
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

USERNAME = os.environ.get("GITHUB_USER", "archit7-beep")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
ROOT_DIR = Path(__file__).resolve().parents[2]

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
      }
    }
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

LEVEL_MAP = {
    "NONE": 0,
    "FIRST_QUARTILE": 1,
    "SECOND_QUARTILE": 2,
    "THIRD_QUARTILE": 3,
    "FOURTH_QUARTILE": 4,
}


def fetch_github_data() -> dict:
    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "archit7-beep-profile-sync",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "errors" in data:
        raise RuntimeError(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def update_banner(repos: int, followers: int, stars: int) -> None:
    banner_path = ROOT_DIR / "banner.svg"
    text = banner_path.read_text(encoding="utf-8")
    for label, value in [("PIN 01 &#183; REPOS", repos), ("PIN 03 &#183; FOLLOW", followers), ("PIN 04 &#183; STARS", stars)]:
        text = re.sub(
            rf"({label}</text>\s*<text[^>]*>)\d+(</text>)",
            rf"\g<1>{value}\2",
            text,
        )
    ET.fromstring(text)
    banner_path.write_text(text, encoding="utf-8", newline="\n")


def render_space_shooter(weeks: list[dict], total_contribs: int) -> None:
    w, h = 846, 204
    grid_x, grid_y = 58, 40
    cell_w, cell_h, step_x, step_y = 10, 9, 14, 11
    palette = ["#E3E7E2", "#BFE0CE", "#63B08B", "#1C6B4A", "#B87D14"]

    recent_weeks = weeks[-53:]
    while len(recent_weeks) < 53:
        recent_weeks.insert(0, {"contributionDays": [{"contributionCount": 0, "contributionLevel": "NONE"}] * 7})

    grid: list[list[int]] = []
    active: list[tuple[int, int, int]] = []
    for c, wk in enumerate(recent_weeks):
        days = wk.get("contributionDays") or []
        col: list[int] = []
        for r in range(7):
            lvl = LEVEL_MAP.get(str(days[r].get("contributionLevel", "NONE")), 0) if r < len(days) else 0
            col.append(lvl)
            if lvl > 0:
                active.append((c, r, lvl))
        grid.append(col)

    # Pick up to 24 highest-activity targets distributed across the year
    active.sort(key=lambda item: (-item[2], item[0], item[1]))
    targets = sorted(active[:24], key=lambda item: (item[0], item[1]))
    target_idx = {(c, r): idx for idx, (c, r, _) in enumerate(targets)}

    n_targets = len(targets)
    dur = 16.0
    css_lines: list[str] = []
    ship_kf: list[str] = []

    if n_targets > 0:
        ship_y = 132.0
        for idx, (c, r, _) in enumerate(targets):
            tx = grid_x + c * step_x + cell_w / 2.0
            ty = grid_y + r * step_y + cell_h / 2.0
            t_start = (idx / n_targets) * 92.0
            t_arrive = t_start + (36.0 / n_targets)
            t_hit = min(98.0, t_arrive + (28.0 / n_targets))
            t_fade = min(99.5, t_hit + 2.5)
            ship_kf.append(f"{t_start:.2f}% {{ transform: translate({tx - 15.5:.1f}px, {ship_y:.1f}px); }}")
            ship_kf.append(f"{t_arrive:.2f}% {{ transform: translate({tx - 15.5:.1f}px, {ship_y:.1f}px); }}")
            css_lines.append(
                f"@keyframes shoot-s{idx} {{ 0%, {t_arrive - 0.05:.2f}% {{ opacity: 0; transform: translate({tx - 1.5:.1f}px, {ship_y - 4:.1f}px); }} "
                f"{t_arrive:.2f}% {{ opacity: 1; transform: translate({tx - 1.5:.1f}px, {ship_y - 6:.1f}px); }} "
                f"{t_hit:.2f}% {{ opacity: 1; transform: translate({tx - 1.5:.1f}px, {ty:.1f}px); }} "
                f"{t_fade:.2f}%, 100% {{ opacity: 0; transform: translate({tx - 1.5:.1f}px, {ty:.1f}px); }} }}"
            )
            css_lines.append(
                f"@keyframes shoot-f{idx} {{ 0%, {t_hit - 0.05:.2f}% {{ opacity: 0; transform: translate({tx:.1f}px, {ty:.1f}px) scale(0.3); }} "
                f"{t_hit:.2f}% {{ opacity: 1; transform: translate({tx:.1f}px, {ty:.1f}px) scale(0.9); }} "
                f"{t_fade:.2f}%, 100% {{ opacity: 0; transform: translate({tx:.1f}px, {ty:.1f}px) scale(1.4); }} }}"
            )
            css_lines.append(
                f"@keyframes shoot-t{idx} {{ 0%, {t_hit:.2f}% {{ opacity: 1; }} {t_fade:.2f}%, 96% {{ opacity: 0.12; }} 100% {{ opacity: 1; }} }}"
            )
            css_lines.append(f".s{idx} {{ animation: shoot-s{idx} {dur:.1f}s linear infinite; }}")
            css_lines.append(f".f{idx} {{ animation: shoot-f{idx} {dur:.1f}s linear infinite; }}")
            css_lines.append(f".t{idx} {{ animation: shoot-t{idx} {dur:.1f}s linear infinite; }}")
        first_tx = grid_x + targets[0][0] * step_x + cell_w / 2.0 - 15.5
        ship_kf.append(f"100% {{ transform: translate({first_tx:.1f}px, {ship_y:.1f}px); }}")
    else:
        ship_kf = ["0%, 100% { transform: translate(400px, 132px); }"]

    css_lines.insert(0, f"@keyframes shoot-ship {{ {' '.join(ship_kf)} }}")
    css_lines.append(f".ship {{ animation: shoot-ship {dur:.1f}s linear infinite; }}")

    cells_svg: list[str] = []
    for c in range(53):
        for r in range(7):
            cx = grid_x + c * step_x
            cy = grid_y + r * step_y
            lvl = grid[c][r]
            fill = palette[lvl]
            tidx = target_idx.get((c, r))
            if tidx is not None:
                cells_svg.append(
                    f'<rect x="{cx}" y="{cy}" width="{cell_w}" height="{cell_h}" fill="{palette[0]}" shape-rendering="crispEdges"/>'
                    f'<rect class="t{tidx}" x="{cx}" y="{cy}" width="{cell_w}" height="{cell_h}" fill="{fill}" shape-rendering="crispEdges"/>'
                )
            else:
                cells_svg.append(
                    f'<rect x="{cx}" y="{cy}" width="{cell_w}" height="{cell_h}" fill="{fill}" shape-rendering="crispEdges"/>'
                )

    lasers_svg = "".join(
        f'<rect class="s{i}" x="0" y="0" width="3" height="9" fill="#B87D14" shape-rendering="crispEdges"/>'
        f'<circle class="f{i}" cx="0" cy="0" r="6" fill="none" stroke="#B87D14" stroke-width="1.5"/>'
        for i in range(n_targets)
    )

    legend_dots = "".join(
        f'<rect x="{742 + idx * 12}" y="179" width="9" height="8" fill="{col}" shape-rendering="crispEdges"/>'
        for idx, col in enumerate(palette)
    )

    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="Contribution Space Shooter for @{USERNAME}">
  <title>Space Shooter — @{USERNAME}</title>
  <style>
    {chr(10).join("    " + ln for ln in css_lines)}
    @media (prefers-reduced-motion: reduce) {{
      .ship, [class^="s"], [class^="f"], [class^="t"] {{ animation: none !important; }}
    }}
  </style>

  <!-- PCB Solder Mask Frame -->
  <rect x="0.5" y="0.5" width="{w - 1}" height="{h - 1}" rx="6" fill="#FAF9F5" stroke="#1C4F38" stroke-width="1.5"/>
  <rect x="6" y="6" width="{w - 12}" height="{h - 12}" rx="4" fill="none" stroke="#D8DFD8" stroke-width="0.9"/>
  <path d="M 16 28 L 32 28 L 40 20 L {w - 20} 20" fill="none" stroke="#D8DFD8" stroke-opacity="0.8" stroke-width="0.9"/>
  <circle cx="14" cy="14" r="3.8" fill="#B87D14"/><circle cx="14" cy="14" r="1.5" fill="#FAF9F5"/>
  <circle cx="{w - 14}" cy="14" r="3.8" fill="#B87D14"/><circle cx="{w - 14}" cy="14" r="1.5" fill="#FAF9F5"/>
  <circle cx="14" cy="{h - 14}" r="3.8" fill="#B87D14"/><circle cx="14" cy="{h - 14}" r="1.5" fill="#FAF9F5"/>
  <circle cx="{w - 14}" cy="{h - 14}" r="3.8" fill="#B87D14"/><circle cx="{w - 14}" cy="{h - 14}" r="1.5" fill="#FAF9F5"/>

  <rect x="26" y="12" width="6" height="6" fill="#B87D14" shape-rendering="crispEdges"/>
  <text x="38" y="18.5" font-family="'JetBrains Mono','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace" font-size="9.5" font-weight="700" fill="#16211B">SPACE SHOOTER</text>
  <text x="{w - 26}" y="18.5" text-anchor="end" font-family="'JetBrains Mono','SFMono-Regular',Consolas,'Liberation Mono',Menlo,monospace" font-size="9" font-weight="600" fill="#B87D14">@{USERNAME} &#183; LIVE SVG</text>
  <line x1="16" y1="31" x2="{w - 16}" y2="31" stroke="#D8DFD8" stroke-width="0.9"/>

  <text x="50" y="58.5" text-anchor="end" font-family="'JetBrains Mono',monospace" font-size="8" fill="#67786E">MON</text>
  <text x="50" y="80.5" text-anchor="end" font-family="'JetBrains Mono',monospace" font-size="8" fill="#67786E">WED</text>
  <text x="50" y="102.5" text-anchor="end" font-family="'JetBrains Mono',monospace" font-size="8" fill="#67786E">FRI</text>

  <!-- Live 53x7 Contribution Matrix -->
  <g>{"".join(cells_svg)}</g>

  <!-- Ship Rail -->
  <path d="M 58 145 H 240 L 252 138 H 590 L 602 145 H 796" fill="none" stroke="#D4A64A" stroke-opacity="0.45" stroke-width="1"/>

  <!-- Animated Lasers & Hits -->
  {lasers_svg}

  <!-- Animated U7 QFP-SHIP -->
  <g class="ship">
    <g fill="#B87D14">
      <rect x="7" y="0" width="2.5" height="4"/><rect x="14" y="0" width="2.5" height="4"/><rect x="21" y="0" width="2.5" height="4"/>
      <rect x="7" y="22" width="2.5" height="4"/><rect x="14" y="22" width="2.5" height="4"/><rect x="21" y="22" width="2.5" height="4"/>
      <rect x="0" y="7" width="4" height="2.5"/><rect x="0" y="15" width="4" height="2.5"/>
      <rect x="27" y="7" width="4" height="2.5"/><rect x="27" y="15" width="4" height="2.5"/>
    </g>
    <rect x="4" y="4" width="23" height="18" rx="2.5" fill="#18241E" stroke="#B87D14" stroke-width="1.2"/>
    <text x="15.5" y="16" text-anchor="middle" font-family="'JetBrains Mono',monospace" font-size="8.2" font-weight="700" fill="#E5B84B">U7</text>
  </g>

  <!-- Footer -->
  <line x1="16" y1="168" x2="{w - 16}" y2="168" stroke="#D8DFD8" stroke-width="0.9"/>
  <rect x="20" y="179" width="7" height="7" fill="#B87D14" shape-rendering="crispEdges"/>
  <text x="32" y="186" font-family="'JetBrains Mono',monospace" font-size="8.6" font-weight="700" fill="#67786E">GITHUB GRAPHQL &#183; U7 QFP-SHIP &#183; {n_targets} TARGETS</text>
  <text x="702" y="186" text-anchor="end" font-family="'JetBrains Mono',monospace" font-size="8.8" font-weight="700" fill="#16211B">{total_contribs} CONTRIBS</text>
  <text x="736" y="186" text-anchor="end" font-family="'JetBrains Mono',monospace" font-size="8.4" fill="#67786E">LESS</text>
  {legend_dots}
  <text x="804" y="186" font-family="'JetBrains Mono',monospace" font-size="8.4" fill="#67786E">MORE</text>
</svg>
"""
    ET.fromstring(svg)
    (ROOT_DIR / "activity.svg").write_text(svg, encoding="utf-8", newline="\n")


def main() -> None:
    if not TOKEN:
        raise SystemExit("GITHUB_TOKEN is required.")
    user = fetch_github_data()
    repos = int(user["repositories"]["totalCount"])
    stars = sum(int(n["stargazerCount"]) for n in user["repositories"]["nodes"])
    followers = int(user["followers"]["totalCount"])
    cal = user["contributionsCollection"]["contributionCalendar"]
    total_contribs = int(cal["totalContributions"])

    update_banner(repos, followers, stars)
    render_space_shooter(cal["weeks"], total_contribs)
    print(f"Updated banner.svg & activity.svg (repos={repos}, followers={followers}, stars={stars}, contribs={total_contribs})")


if __name__ == "__main__":
    main()
