"""Draw the last 30 days of GitHub contributions as an ECG-style trace (dark & light SVGs).

Each day is one heartbeat (P-QRS-T complex); the R-peak height scales with that day's
contribution count. Outputs `pulse-dark.svg` and `pulse-light.svg` into `dist/`
(override directory with `PULSE_OUT_DIR`).

Usage:
    GH_TOKEN=<token> python scripts/pulse.py [login]
"""

import json
import math
import os
import sys
import urllib.request
from datetime import date
from pathlib import Path

LOGIN = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("PULSE_LOGIN", "elaina-agi")
DAYS = 30
OUT_DIR = Path(os.environ.get("PULSE_OUT_DIR") or Path(__file__).resolve().parent.parent / "dist")

W, H = 1200, 260
LEFT, RIGHT = 58, 1142
TOP_GRID, BOT_GRID = 66, 214
BASE = 186          # y of the flat ECG baseline
MAX_SPIKE = 104     # tallest R peak in px

QUERY = """
query($login: String!) {
  user(login: $login) {
    contributionsCollection {
      contributionCalendar {
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

THEMES = {
    "dark": {
        "bg0": "#0b111c",
        "bg1": "#0e1726",
        "bg2": "#0b1f2e",
        "border": "#1e293b",
        "bloom": "#22d3ee",
        "bloom_op": "0.10",
        "bloom2": "#fb7185",
        "bloom2_op": "0.07",
        "grid_major": "#38bdf8",
        "grid_major_op": "0.085",
        "grid_minor": "#94a3b8",
        "grid_minor_op": "0.035",
        "base_line": "#38bdf8",
        "base_line_op": "0.16",
        "ghost": "#38bdf8",
        "ghost_op": "0.22",
        "area0": "#22d3ee",
        "area0_op": "0.14",
        "area1": "#22d3ee",
        "area1_op": "0.0",
        "trace0": "#38bdf8",
        "trace1": "#2dd4bf",
        "trace2": "#7dd3fc",
        "dot_outer": "#38bdf8",
        "dot_core": "#f0f9ff",
        "heart": "#fb7185",
        "peak": "#fb7185",
        "peak_bg": "#1f1624",
        "peak_stroke": "#fb7185",
        "title": "#7dd3fc",
        "pill_bg": "#0f2035",
        "pill_stroke": "#1e3a54",
        "pill_text": "#5eead4",
        "stat_text": "#94a3b8",
        "stat_num": "#f8fafc",
        "stat_accent": "#5eead4",
        "tick": "#64748b",
        "mote1": "#38bdf8",
        "mote2": "#2dd4bf",
        "mote3": "#fb7185",
        "glow_std": "2.6",
    },
    "light": {
        "bg0": "#ffffff",
        "bg1": "#f4faff",
        "bg2": "#ecfeff",
        "border": "#dbeafe",
        "bloom": "#38bdf8",
        "bloom_op": "0.14",
        "bloom2": "#fb7185",
        "bloom2_op": "0.09",
        "grid_major": "#0284c7",
        "grid_major_op": "0.08",
        "grid_minor": "#0284c7",
        "grid_minor_op": "0.035",
        "base_line": "#0284c7",
        "base_line_op": "0.18",
        "ghost": "#0284c7",
        "ghost_op": "0.20",
        "area0": "#0ea5e9",
        "area0_op": "0.12",
        "area1": "#0ea5e9",
        "area1_op": "0.0",
        "trace0": "#0284c7",
        "trace1": "#0d9488",
        "trace2": "#0ea5e9",
        "dot_outer": "#0284c7",
        "dot_core": "#ffffff",
        "heart": "#f43f5e",
        "peak": "#e11d48",
        "peak_bg": "#fff1f2",
        "peak_stroke": "#fda4af",
        "title": "#0369a1",
        "pill_bg": "#ffffff",
        "pill_stroke": "#cbd5e1",
        "pill_text": "#0d9488",
        "stat_text": "#64748b",
        "stat_num": "#0f172a",
        "stat_accent": "#0d9488",
        "tick": "#64748b",
        "mote1": "#0284c7",
        "mote2": "#0d9488",
        "mote3": "#f43f5e",
        "glow_std": "1.8",
    },
}


def fetch_days():
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("Set GH_TOKEN or GITHUB_TOKEN")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "pulse-svg"},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        payload = json.load(resp)
    if payload.get("errors"):
        sys.exit(f"GraphQL error: {payload['errors']}")
    weeks = payload["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    return [(date.fromisoformat(d["date"]), d["contributionCount"]) for d in days][-DAYS:]


def beat(x0, w, h):
    """Points of one ECG heartbeat (P-QRS-T) starting at x0, width w, R peak height h."""
    if h == 0:
        return [(x0 + w, BASE)]
    return [
        (x0 + 0.14 * w, BASE),
        (x0 + 0.22 * w, BASE - 0.08 * h),   # P wave
        (x0 + 0.30 * w, BASE),
        (x0 + 0.37 * w, BASE + 0.10 * h),   # Q dip
        (x0 + 0.46 * w, BASE - h),          # R peak
        (x0 + 0.54 * w, BASE + 0.20 * h),   # S dip
        (x0 + 0.62 * w, BASE),
        (x0 + 0.72 * w, BASE - 0.14 * h),   # T wave
        (x0 + 0.85 * w, BASE),
        (x0 + w, BASE),
    ]


def build(days, theme_name="dark"):
    t = THEMES[theme_name]
    counts = [c for _, c in days]
    total = sum(counts)
    peak = max(counts) if counts else 0
    active = sum(1 for c in counts if c > 0)
    step = (RIGHT - LEFT) / len(days)

    points = [(LEFT, BASE)]
    tick_labels = []
    peak_info = None

    for i, (day, count) in enumerate(days):
        x0 = LEFT + i * step
        h = 0 if (count == 0 or peak == 0) else 15 + (MAX_SPIKE - 15) * math.sqrt(count / peak)
        points += beat(x0, step, h)
        if i % 5 == 0 or i == len(days) - 1:
            tick_labels.append((x0 + step / 2, f"{day:%b} {day.day}"))
        if count == peak and count > 0 and peak_info is None:
            peak_info = (x0 + 0.46 * step, BASE - h, count, f"{day:%b} {day.day}")

    trace_d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in points)
    area_d = f"{trace_d} L{RIGHT:.1f} {BOT_GRID} L{LEFT:.1f} {BOT_GRID} Z"

    # Fine oscilloscope grid (minor + major lines)
    minor_lines = []
    major_lines = []
    for idx, y in enumerate(range(TOP_GRID, BOT_GRID + 1, 18)):
        line = f'<line x1="{LEFT}" y1="{y}" x2="{RIGHT}" y2="{y}"/>'
        (major_lines if idx % 2 == 0 else minor_lines).append(line)
    for i in range(len(days) + 1):
        x = LEFT + i * step
        line = f'<line x1="{x:.1f}" y1="{TOP_GRID}" x2="{x:.1f}" y2="{BOT_GRID}"/>'
        (major_lines if i % 5 == 0 else minor_lines).append(line)

    ticks_svg = "".join(
        f'<text x="{x:.1f}" y="238" text-anchor="middle">{text}</text>'
        for x, text in tick_labels
    )

    peak_svg = ""
    if peak_info:
        px, py, pcount, pdate = peak_info
        badge_text = f"PEAK {pcount}"
        bw = 66 if pcount < 100 else 74
        bx = max(LEFT + 4, min(RIGHT - bw - 4, px - bw / 2))
        by = max(TOP_GRID + 2, py - 30)
        peak_svg = f"""
    <g>
      <circle cx="{px:.1f}" cy="{py:.1f}" r="4.2" fill="{t['peak']}" opacity="0.28"/>
      <circle cx="{px:.1f}" cy="{py:.1f}" r="2.2" fill="{t['peak']}"/>
      <rect x="{bx:.1f}" y="{by:.1f}" width="{bw}" height="20" rx="10" fill="{t['peak_bg']}" stroke="{t['peak_stroke']}" stroke-opacity="0.6" stroke-width="1"/>
      <text x="{bx + bw / 2:.1f}" y="{by + 13.5:.1f}" text-anchor="middle" class="mono" font-size="10.5" font-weight="600" fill="{t['peak']}">{badge_text}</text>
    </g>"""

    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="Contribution pulse: {total} contributions in the last {len(days)} days, {active} active days, peak {peak} in one day">
  <defs>
    <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{t['bg0']}"/>
      <stop offset="55%" stop-color="{t['bg1']}"/>
      <stop offset="100%" stop-color="{t['bg2']}"/>
    </linearGradient>

    <radialGradient id="bloomA" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="{t['bloom']}" stop-opacity="{t['bloom_op']}"/>
      <stop offset="100%" stop-color="{t['bloom']}" stop-opacity="0"/>
    </radialGradient>

    <radialGradient id="bloomB" cx="0.5" cy="0.5" r="0.5">
      <stop offset="0%" stop-color="{t['bloom2']}" stop-opacity="{t['bloom2_op']}"/>
      <stop offset="100%" stop-color="{t['bloom2']}" stop-opacity="0"/>
    </radialGradient>

    <linearGradient id="traceGrad" x1="0" y1="0" x2="1" y2="0">
      <stop offset="0%" stop-color="{t['trace0']}" stop-opacity="0.45"/>
      <stop offset="45%" stop-color="{t['trace1']}"/>
      <stop offset="100%" stop-color="{t['trace2']}"/>
    </linearGradient>

    <linearGradient id="areaGrad" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0%" stop-color="{t['area0']}" stop-opacity="{t['area0_op']}"/>
      <stop offset="100%" stop-color="{t['area1']}" stop-opacity="{t['area1_op']}"/>
    </linearGradient>

    <filter id="glow" x="-30%" y="-30%" width="160%" height="160%">
      <feGaussianBlur stdDeviation="{t['glow_std']}" result="b"/>
      <feMerge>
        <feMergeNode in="b"/>
        <feMergeNode in="SourceGraphic"/>
      </feMerge>
    </filter>

    <clipPath id="frame"><rect width="{W}" height="{H}" rx="16"/></clipPath>
    <path id="trace" pathLength="1000" d="{trace_d}"/>

    <style>
      .sans {{ font-family: 'Segoe UI', -apple-system, BlinkMacSystemFont, 'PingFang SC', 'Hiragino Sans GB', 'Microsoft YaHei', sans-serif; }}
      .mono {{ font-family: ui-monospace, 'SF Mono', 'Cascadia Code', Consolas, 'Liberation Mono', monospace; }}
      .gridMinor line {{ stroke: {t['grid_minor']}; stroke-opacity: {t['grid_minor_op']}; stroke-width: 1; }}
      .gridMajor line {{ stroke: {t['grid_major']}; stroke-opacity: {t['grid_major_op']}; stroke-width: 1; }}
      .ghost {{ fill: none; stroke: {t['ghost']}; stroke-opacity: {t['ghost_op']}; stroke-width: 1.8; stroke-linejoin: round; stroke-linecap: round; }}
      .live {{ fill: none; stroke: url(#traceGrad); stroke-width: 2.5; stroke-linejoin: round; stroke-linecap: round;
               stroke-dasharray: 1000; stroke-dashoffset: 1000; animation: draw 7.5s linear infinite; }}
      .heart {{ transform-origin: 68px 34px; animation: beat 1.2s ease-in-out infinite; }}
      .moteA {{ animation: moteUp 9s linear infinite; }}
      .moteB {{ animation: moteUp 12s linear -4s infinite; }}
      .moteC {{ animation: moteUp 14s linear -8s infinite; }}
      .moteD {{ animation: moteUp 10.5s linear -2s infinite; }}
      @keyframes draw {{
        0%   {{ stroke-dashoffset: 1000; opacity: 1; }}
        74%  {{ stroke-dashoffset: 0; opacity: 1; }}
        92%  {{ stroke-dashoffset: 0; opacity: 1; }}
        100% {{ stroke-dashoffset: 0; opacity: 0; }}
      }}
      @keyframes beat {{
        0%, 100% {{ transform: scale(1); }}
        14% {{ transform: scale(1.24); }}
        28% {{ transform: scale(1); }}
        42% {{ transform: scale(1.14); }}
        56% {{ transform: scale(1); }}
      }}
      @keyframes moteUp {{
        0%   {{ transform: translate(0px, 16px); opacity: 0; }}
        22%  {{ opacity: 0.75; }}
        78%  {{ opacity: 0.45; }}
        100% {{ transform: translate(16px, -54px); opacity: 0; }}
      }}
    </style>
  </defs>

  <g clip-path="url(#frame)">
    <rect width="{W}" height="{H}" fill="url(#bg)"/>
    <circle cx="960" cy="70" r="280" fill="url(#bloomA)"/>
    <circle cx="220" cy="210" r="220" fill="url(#bloomB)"/>

    <!-- Oscilloscope grid -->
    <g class="gridMinor">{"".join(minor_lines)}</g>
    <g class="gridMajor">{"".join(major_lines)}</g>
    <line x1="{LEFT}" y1="{BASE}" x2="{RIGHT}" y2="{BASE}" stroke="{t['base_line']}" stroke-opacity="{t['base_line_op']}" stroke-width="1" stroke-dasharray="3 5"/>

    <!-- Subtle ambient particles -->
    <g>
      <g transform="translate(170 198)"><circle class="moteA" r="1.5" fill="{t['mote1']}"/></g>
      <g transform="translate(340 176)"><circle class="moteB" r="1.4" fill="{t['mote2']}"/></g>
      <g transform="translate(520 202)"><circle class="moteC" r="1.6" fill="{t['mote3']}"/></g>
      <g transform="translate(690 164)"><circle class="moteD" r="1.4" fill="{t['mote1']}"/></g>
      <g transform="translate(860 196)"><circle class="moteA" r="1.7" fill="{t['mote2']}"/></g>
      <g transform="translate(1030 162)"><circle class="moteB" r="1.5" fill="{t['mote3']}"/></g>
      <g transform="translate(1110 194)"><circle class="moteD" r="1.4" fill="{t['mote1']}"/></g>
    </g>

    <!-- Header bar -->
    <path class="heart" fill="{t['heart']}" d="M68 41.5 l-8.2 -8 a4.9 4.9 0 0 1 6.9 -6.9 l1.3 1.3 1.3 -1.3 a4.9 4.9 0 0 1 6.9 6.9z"/>
    <text x="88" y="39.5" class="mono" font-size="14.5" font-weight="600" fill="{t['title']}" letter-spacing="1.8">CONTRIBUTION PULSE</text>
    <rect x="292" y="22.5" width="78" height="22" rx="11" fill="{t['pill_bg']}" stroke="{t['pill_stroke']}" stroke-width="1"/>
    <text x="331" y="37" text-anchor="middle" class="mono" font-size="10.5" fill="{t['pill_text']}" letter-spacing="1">LAST {len(days)}D</text>

    <text x="{RIGHT}" y="39.5" class="sans" font-size="14.5" fill="{t['stat_text']}" text-anchor="end">
      <tspan fill="{t['stat_num']}" font-weight="700">{total}</tspan> contributions  ·  <tspan fill="{t['stat_accent']}" font-weight="600">{active}</tspan> active days  ·  peak <tspan fill="{t['peak']}" font-weight="600">{peak}</tspan>/day
    </text>

    <!-- Subtle area fill + ghost & live ECG waveform -->
    <path d="{area_d}" fill="url(#areaGrad)"/>
    <use href="#trace" class="ghost"/>
    <use href="#trace" class="live" filter="url(#glow)"/>
    {peak_svg}

    <!-- Leading scan particle riding the waveform -->
    <g>
      <circle r="7" fill="{t['dot_outer']}" opacity="0.28">
        <animateMotion dur="7.5s" repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;0.74;1" calcMode="linear"><mpath href="#trace"/></animateMotion>
        <animate attributeName="opacity" dur="7.5s" repeatCount="indefinite" values="0.32;0.32;0;0" keyTimes="0;0.74;0.78;1"/>
      </circle>
      <circle r="3.4" fill="{t['dot_outer']}" filter="url(#glow)">
        <animateMotion dur="7.5s" repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;0.74;1" calcMode="linear"><mpath href="#trace"/></animateMotion>
        <animate attributeName="opacity" dur="7.5s" repeatCount="indefinite" values="1;1;0;0" keyTimes="0;0.74;0.78;1"/>
      </circle>
      <circle r="1.5" fill="{t['dot_core']}">
        <animateMotion dur="7.5s" repeatCount="indefinite" keyPoints="0;1;1" keyTimes="0;0.74;1" calcMode="linear"><mpath href="#trace"/></animateMotion>
        <animate attributeName="opacity" dur="7.5s" repeatCount="indefinite" values="1;1;0;0" keyTimes="0;0.74;0.78;1"/>
      </circle>
    </g>

    <!-- Date axis ticks -->
    <g class="mono" font-size="11.5" fill="{t['tick']}">{ticks_svg}</g>

    <rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="15.5" fill="none" stroke="{t['border']}"/>
  </g>
</svg>
"""


def main():
    days = fetch_days()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for mode in ("dark", "light"):
        out = OUT_DIR / f"pulse-{mode}.svg"
        out.write_text(build(days, mode), encoding="utf-8", newline="\n")
        print(f"wrote {out}")
    print(f"done ({sum(c for _, c in days)} contributions over {len(days)} days)")


if __name__ == "__main__":
    main()
