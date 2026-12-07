"""Expanding PCB Hypertree + Dark Terminal Green Animated SVG Card Generator (pure stdlib).

Generates dark (card.svg) and light (card-light.svg) variants driven by real GitHub
contribution data and recently pushed public repositories.

Exponential Tier Progression (never caps, always asks for more):
  Tier 1:    0 ->  200  (8 primary trunks)
  Tier 2:  200 ->  400  (+16 secondary branches)
  Tier 3:  400 ->  800  (+32 tertiary branches)
  Tier 4:  800 -> 1600  (+64 quaternary hyper-branches + hyper-bus ring)
  Tier k: base * 2^(k-2) -> base * 2^(k-1)  (overclock rings + infinite expansion)
"""
import argparse
import datetime as dt
import json
import math
import os
import urllib.request
from html import escape

MONO = "ui-monospace,SFMono-Regular,Menlo,Consolas,'DejaVu Sans Mono',monospace"

DARK = dict(
    bg="#090b0d",
    surface="#0e1114",
    border="#1e242a",
    header_bg="#07090b",
    text="#e4e8ec",
    sub="#7a848e",
    key="#4ade80",
    accent_main="#22c55e",
    accent_bright="#4ade80",
    accent_dim="#15803d",
    track="#1a2026",
)

LIGHT = dict(
    bg="#f3f5f7",
    surface="#ffffff",
    border="#cfd6dd",
    header_bg="#e8ecef",
    text="#11161a",
    sub="#545e68",
    key="#15803d",
    accent_main="#16a34a",
    accent_bright="#15803d",
    accent_dim="#166534",
    track="#dde3e8",
)


def api(url, token, body=None):
    req = urllib.request.Request(url, data=json.dumps(body).encode() if body else None)
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("User-Agent", "profile-card-pcb-hypertree")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_stats(user, token):
    info = api(f"https://api.github.com/users/{user}", token)
    created = dt.datetime.fromisoformat(info["created_at"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    parts = []
    for year in range(created.year, now.year + 1):
        end = min(dt.datetime(year, 12, 31, 23, 59, 59, tzinfo=dt.timezone.utc), now)
        start = max(dt.datetime(year, 1, 1, tzinfo=dt.timezone.utc), created)
        parts.append(
            f'y{year}: contributionsCollection(from: "{start:%Y-%m-%dT%H:%M:%SZ}", '
            f'to: "{end:%Y-%m-%dT%H:%M:%SZ}") {{ contributionCalendar {{ totalContributions }} }}'
        )
    data = api("https://api.github.com/graphql", token, {"query": f'{{ user(login: "{user}") {{ {" ".join(parts)} }} }}'})
    yearly = {k: v["contributionCalendar"]["totalContributions"] for k, v in data["data"]["user"].items()}
    total = sum(yearly.values())
    current_year = yearly.get(f"y{now.year}", 0)

    repos_raw = api(f"https://api.github.com/users/{user}/repos?sort=pushed&direction=desc&per_page=10", token)
    recent = []
    for r in repos_raw:
        if r.get("private") or r.get("name", "").lower() == user.lower():
            continue
        pushed = r.get("pushed_at", "")
        date_str = f"{pushed[8:10]}/{pushed[5:7]}" if len(pushed) >= 10 else "--/--"
        lang = r.get("language") or "Code"
        recent.append((date_str, r["name"], lang))
        if len(recent) == 3:
            break

    return total, current_year, now.year, info["public_repos"], recent


def trunc(text, maxlen):
    return text if len(text) <= maxlen else text[: maxlen - 1] + "…"


def fmt_num(n):
    if n >= 10000:
        return f"{n / 1000:.1f}k"
    return str(n)


def compute_tier(total, base_goal=200, factor=2):
    """Exponential progression: 200 -> 400 -> 800 -> 1600 -> 3200 -> ... forever."""
    tier = 1
    prev_goal = 0
    goal = max(base_goal, 1)
    while total >= goal:
        tier += 1
        prev_goal = goal
        goal = goal * factor
    tier_done = total - prev_goal
    tier_span = goal - prev_goal
    tier_ratio = min(max(tier_done / tier_span, 0.0), 1.0)
    remaining = goal - total
    next_goal = goal * factor
    return {
        "tier": tier,
        "prev_goal": prev_goal,
        "goal": goal,
        "next_goal": next_goal,
        "tier_done": tier_done,
        "tier_span": tier_span,
        "tier_ratio": tier_ratio,
        "remaining": remaining,
    }


def pcb_octilinear_path(x0, y0, x1, y1):
    """Route a segment between (x0, y0) and (x1, y1) using authentic 0/90 + 45-degree PCB chamfer."""
    dx = x1 - x0
    dy = y1 - y0
    adx = abs(dx)
    ady = abs(dy)
    if adx < 0.8 or ady < 0.8 or abs(adx - ady) < 0.8:
        return f"M {x0:.1f} {y0:.1f} L {x1:.1f} {y1:.1f}"
    if adx > ady:
        mx = x0 + math.copysign(adx - ady, dx)
        my = y0
    else:
        mx = x0
        my = y0 + math.copysign(ady - adx, dy)
    return f"M {x0:.1f} {y0:.1f} L {mx:.1f} {my:.1f} L {x1:.1f} {y1:.1f}"


def generate_hypertree(max_depth):
    """Generate radial binary PCB hypertree layers in local coordinates centered at (0, 0).

    Depth 1:  8 primary trunks radiating from the MCU edge (r = 30 -> 86)
    Depth 2: 16 secondary branches (each trunk splits +-24 deg)
    Depth 3: 32 tertiary branches (each splits +-12.5 deg)
    Depth 4: 64 quaternary branches (each splits +-6.5 deg)
    """
    visual_depth = min(max_depth, 4)
    # Slight horizontal stretch so the tree fills the wider PCB panel cleanly
    ax, ay = 1.12, 0.94

    # Depth 1 starts from the 8 symmetrical points around the 56x56 MCU perimeter
    # Angles: 0, 45, 90, 135, 180, 225, 270, 315 degrees (starting from West-Top clockwise)
    base_angles = [math.radians(a) for a in (-135, -90, -45, 0, 45, 90, 135, 180)]
    r_chip = 30.0
    lengths = {1: 58.0, 2: 48.0, 3: 39.0, 4: 31.0}
    spreads = {2: math.radians(22.5), 3: math.radians(11.8), 4: math.radians(6.2)}

    layers = {}
    depth1 = []
    for idx, ang in enumerate(base_angles):
        # Start slightly inside the chip body so traces emerge cleanly from under the MCU package
        ca, sa = math.cos(ang), math.sin(ang)
        sx = ca * 22.0
        sy = sa * 22.0
        ex = ca * (r_chip + lengths[1]) * ax
        ey = sa * (r_chip + lengths[1]) * ay
        depth1.append({
            "depth": 1,
            "idx": idx,
            "x0": sx,
            "y0": sy,
            "x1": ex,
            "y1": ey,
            "angle": ang,
        })
    layers[1] = depth1

    for d in range(2, visual_depth + 1):
        prev_layer = layers[d - 1]
        cur_layer = []
        sp = spreads[d]
        L = lengths[d]
        b_idx = 0
        for parent in prev_layer:
            px, py, pang = parent["x1"], parent["y1"], parent["angle"]
            for sign in (-1, 1):
                ang = pang + sign * sp
                ex = px + math.cos(ang) * L * ax
                ey = py + math.sin(ang) * L * ay
                cur_layer.append({
                    "depth": d,
                    "idx": b_idx,
                    "x0": px,
                    "y0": py,
                    "x1": ex,
                    "y1": ey,
                    "angle": ang,
                })
                b_idx += 1
        layers[d] = cur_layer

    return layers, visual_depth


def build_pcb_panel(total, prog):
    """Left panel: matte near-black PCB board with expanding CPU hypertree."""
    tier = prog["tier"]
    tier_ratio = prog["tier_ratio"]
    goal = prog["goal"]
    next_goal = prog["next_goal"]

    layers, visual_depth = generate_hypertree(tier)
    active_layer_depth = visual_depth
    active_layer_branches = layers[active_layer_depth]
    total_active_layer = len(active_layer_branches)
    active_count = int(tier_ratio * total_active_layer)
    if prog["tier_done"] > 0 and active_count == 0:
        active_count = 1
    active_count = min(active_count, total_active_layer - 1)

    # Compute bounding box of all generated nodes to auto-fit smoothly into the PCB safe zone
    # Safe zone: center (166, 152), half-width 124, half-height 96
    cx, cy = 166.0, 152.0
    max_abs_x = 34.0
    max_abs_y = 34.0
    for d in range(1, visual_depth + 1):
        for br in layers[d]:
            max_abs_x = max(max_abs_x, abs(br["x1"]))
            max_abs_y = max(max_abs_y, abs(br["y1"]))
    scale = min(122.0 / max_abs_x, 94.0 / max_abs_y, 1.0)

    def tx(x):
        return cx + x * scale

    def ty(y):
        return cy + y * scale

    # Background PCB grid dots & corner mounting holes
    dots = []
    for gx in range(32, 312, 20):
        for gy in range(32, 312, 20):
            dots.append(f'<circle cx="{gx}" cy="{gy}" r="0.9" fill="#1b2127"/>')

    holes = []
    for hx, hy in ((30, 30), (302, 30), (30, 306), (302, 306)):
        holes.append(
            f'<circle cx="{hx}" cy="{hy}" r="5.5" fill="#050708" stroke="#36404a" stroke-width="1.4"/>'
            f'<circle cx="{hx}" cy="{hy}" r="2" fill="#1b2229"/>'
        )

    # Hyper-ring interconnects for completed layers (gives the true "hypertree" cross-bus look)
    hyper_rings = []
    for d in range(1, visual_depth):
        pts = layers[d]
        ring_coords = " ".join(f"{tx(b['x1']):.1f},{ty(b['y1']):.1f}" for b in pts)
        op = 0.24 if d == 1 else 0.18
        hyper_rings.append(
            f'<polygon points="{ring_coords}" fill="none" stroke="#22c55e" stroke-width="0.9" stroke-dasharray="3 4" opacity="{op}"/>'
        )
    # Extra overclock outer halo rings for Tier 5+
    if tier >= 5:
        extra_rings = min(tier - 4, 3)
        for r_idx in range(extra_rings):
            rx = 124 - r_idx * 5
            ry = 96 - r_idx * 4
            hyper_rings.append(
                f'<ellipse class="cpu-halo" cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx}" ry="{ry}" fill="none" stroke="#4ade80" stroke-width="1" stroke-dasharray="6 6" opacity="0.28"/>'
            )

    # Render branches from deepest to shallowest (or shallowest to deepest so pads sit on top)
    trace_els = []
    pad_els = []

    depth_colors = {
        1: ("#22c55e", "#4ade80"),
        2: ("#4ade80", "#86efac"),
        3: ("#22c55e", "#86efac"),
        4: ("#4ade80", "#bbf7d0"),
    }
    depth_widths = {1: 2.0, 2: 1.55, 3: 1.2, 4: 0.95}
    depth_pad_r = {1: 3.4, 2: 2.7, 3: 2.1, 4: 1.7}

    for d in range(1, visual_depth + 1):
        col_main, col_hi = depth_colors[d]
        sw = max(depth_widths[d] * (0.85 + 0.15 * scale), 0.85)
        pr = max(depth_pad_r[d] * (0.78 + 0.22 * scale), 1.4)
        is_completed_layer = d < visual_depth

        for idx, br in enumerate(layers[d]):
            x0, y0 = tx(br["x0"]), ty(br["y0"])
            x1, y1 = tx(br["x1"]), ty(br["y1"])
            path_d = pcb_octilinear_path(x0, y0, x1, y1)

            if is_completed_layer:
                is_on = True
                is_current = False
            else:
                is_on = idx < active_count
                is_current = idx == active_count

            if is_on:
                trace_els.append(
                    f'<path d="{path_d}" fill="none" stroke="{col_main}" stroke-width="{sw:.2f}" stroke-linecap="round" stroke-linejoin="round" opacity="0.88"/>'
                )
                # Keep traveling energy packets crisp without flooding DOM at depth 4
                if d <= 2 or idx % 2 == 0:
                    delay = f"{((d * 0.6 + idx * 0.27) % 3.0):.2f}s"
                    trace_els.append(
                        f'<path class="flow" d="{path_d}" pathLength="100" fill="none" stroke="#bbf7d0" stroke-width="{sw:.2f}" stroke-linecap="round" stroke-linejoin="round" style="animation-delay:{delay};"/>'
                    )
                if is_completed_layer:
                    # Upgraded micro-router hub pad where child branches sprout
                    pad_els.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{pr * 1.9:.1f}" fill="{col_main}" opacity="0.18"/>')
                    pad_els.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{pr:.1f}" fill="#080a0c" stroke="{col_hi}" stroke-width="1.3"/>')
                    pad_els.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{pr * 0.45:.1f}" fill="{col_hi}"/>')
                else:
                    pad_els.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{pr * 1.85:.1f}" fill="{col_main}" opacity="0.22"/>')
                    pad_els.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{pr:.1f}" fill="{col_hi}"/>')
            elif is_current:
                # Active growing branch: burning fuse + bright spark tip
                trace_els.append(
                    f'<path d="{path_d}" fill="none" stroke="#1e262d" stroke-width="{sw:.2f}" stroke-linecap="round" stroke-linejoin="round"/>'
                )
                trace_els.append(
                    f'<path class="fuse-line" d="{path_d}" pathLength="100" fill="none" stroke="#4ade80" stroke-width="{sw + 0.55:.2f}" stroke-linecap="round" stroke-linejoin="round"/>'
                )
                trace_els.append(
                    f'<path class="fuse-spark" d="{path_d}" pathLength="100" fill="none" stroke="#dcfce7" stroke-width="{sw + 0.95:.2f}" stroke-linecap="round" stroke-linejoin="round"/>'
                )
                pad_els.append(f'<circle class="pulse" cx="{x1:.1f}" cy="{y1:.1f}" r="{pr * 2.2:.1f}" fill="#86efac" opacity="0.34"/>')
                pad_els.append(f'<circle class="pulse" cx="{x1:.1f}" cy="{y1:.1f}" r="{pr * 1.05:.1f}" fill="#dcfce7"/>')
            else:
                # Unlit blueprint trace waiting for more commits
                trace_els.append(
                    f'<path d="{path_d}" fill="none" stroke="#1b2229" stroke-width="{max(sw * 0.85, 0.75):.2f}" stroke-linecap="round" stroke-linejoin="round"/>'
                )
                pad_els.append(
                    f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{max(pr * 0.82, 1.2):.1f}" fill="#0a0d10" stroke="#2c353e" stroke-width="1"/>'
                )

    # Central MCU chip scales cleanly with the hypertree (never smaller than 36x36)
    chip_s = max(56.0 * (0.55 + 0.45 * scale), 38.0)
    half_c = chip_s / 2.0
    cx0 = cx - half_c
    cy0 = cy - half_c

    pins = []
    pin_count = 3
    for i in range(pin_count):
        offset = (i - 1) * (chip_s * 0.26)
        # Left & Right pins
        pins.append(f'<rect x="{cx0 - 4.5:.1f}" y="{cy + offset - 1.5:.1f}" width="4.5" height="3" rx="0.8" fill="#5b6670"/>')
        pins.append(f'<rect x="{cx0 + chip_s:.1f}" y="{cy + offset - 1.5:.1f}" width="4.5" height="3" rx="0.8" fill="#5b6670"/>')
        # Top & Bottom pins
        pins.append(f'<rect x="{cx + offset - 1.5:.1f}" y="{cy0 - 4.5:.1f}" width="3" height="4.5" rx="0.8" fill="#5b6670"/>')
        pins.append(f'<rect x="{cx + offset - 1.5:.1f}" y="{cy0 + chip_s:.1f}" width="3" height="4.5" rx="0.8" fill="#5b6670"/>')

    # Compact animated equalizer tucked cleanly in bottom-left footer (zero overlap with tree)
    wave_bars = []
    heights = [4, 9, 6, 12, 8, 13, 7, 10, 5]
    for i, h in enumerate(heights):
        bx = 44 + i * 5.5
        by = 272 - h / 2.0
        c = "#22c55e" if i % 2 == 0 else "#15803d"
        delay = f"{(i * 0.14):.2f}s"
        wave_bars.append(
            f'<rect class="eq-bar" x="{bx:.1f}" y="{by:.1f}" width="3" height="{h}" rx="1.2" fill="{c}" style="transform-box:fill-box;transform-origin:center;animation-delay:{delay};"/>'
        )

    pwr_text = "PWR: ON" if tier < 3 else f"OC: x{2 ** (tier - 1)}"
    mcu_font = 9.5 if chip_s >= 48 else 8.0
    sub_font = 7.5 if chip_s >= 48 else 6.8

    return f'''
  <!-- PCB Left Panel (fixed near-black, expanding hypertree) -->
  <rect x="16" y="16" width="300" height="304" rx="8" fill="#080a0c" stroke="#1f262d" stroke-width="1.2"/>
  {"".join(dots)}
  {"".join(holes)}
  <text x="46" y="34" style="font-size:9px;fill:#67727d;font-family:{MONO};letter-spacing:0.8px;">PCB // HYPER-T{tier}</text>
  <text class="pwr-blink" x="286" y="34" text-anchor="end" style="font-size:9px;fill:#22c55e;font-family:{MONO};">{pwr_text}</text>
  {"".join(hyper_rings)}
  {"".join(trace_els)}
  {"".join(pad_els)}
  {"".join(pins)}
  <!-- Central MCU Core (animated heartbeat glow + scanning ring) -->
  <rect class="cpu-halo" x="{cx0 - 3.5:.1f}" y="{cy0 - 3.5:.1f}" width="{chip_s + 7:.1f}" height="{chip_s + 7:.1f}" rx="8" fill="none" stroke="#22c55e" stroke-width="1.8" opacity="0.28"/>
  <rect class="cpu-border" x="{cx0:.1f}" y="{cy0:.1f}" width="{chip_s:.1f}" height="{chip_s:.1f}" rx="5" fill="#11161b" stroke="#22c55e" stroke-width="1.5"/>
  <rect x="{cx0 + 4.5:.1f}" y="{cy0 + 4.5:.1f}" width="{chip_s - 9:.1f}" height="{chip_s - 9:.1f}" rx="3" fill="#090c0f" stroke="#1e272e" stroke-width="1"/>
  <rect class="cpu-scan" x="{cx0 + 4.5:.1f}" y="{cy0 + 4.5:.1f}" width="{chip_s - 9:.1f}" height="{chip_s - 9:.1f}" rx="3" pathLength="100" fill="none" stroke="#4ade80" stroke-width="1.3"/>
  <circle class="pulse" cx="{cx0 + 8.5:.1f}" cy="{cy0 + 8.5:.1f}" r="1.8" fill="#4ade80"/>
  <text x="{cx:.1f}" y="{cy - 1.5:.1f}" text-anchor="middle" style="font-size:{mcu_font}px;font-weight:700;fill:#e4e8ec;font-family:{MONO};">DB-MCU</text>
  <text x="{cx:.1f}" y="{cy + 10.5:.1f}" text-anchor="middle" style="font-size:{sub_font}px;fill:#4ade80;font-family:{MONO};">T{tier}·{active_count}/{total_active_layer}</text>
  <!-- Bottom silkscreen -->
  {"".join(wave_bars)}
  <text x="286" y="276" text-anchor="end" style="font-size:8.5px;fill:#6e7985;font-family:{MONO};">PUCPR · SENAI</text>
  <text x="44" y="294" style="font-size:9px;font-weight:700;fill:#4ade80;font-family:{MONO};">&gt;&gt; {int(tier_ratio * 100)}% · META {fmt_num(goal)}</text>
  <text x="286" y="294" text-anchor="end" style="font-size:8.5px;fill:#4ade80;font-family:{MONO};opacity:0.75;">NEXT: {fmt_num(next_goal)}</text>
'''


def render(args, stats, t):
    total, year_total, year_num, repos, recent = stats
    prog = compute_tier(total, base_goal=args.goal, factor=2)
    tier = prog["tier"]
    goal = prog["goal"]
    next_goal = prog["next_goal"]
    remaining = prog["remaining"]
    tier_ratio = prog["tier_ratio"]
    pct = tier_ratio * 100.0

    # Active layer node count for terminal readout
    visual_depth = min(tier, 4)
    total_layer_nodes = 8 * (2 ** (visual_depth - 1))
    active_nodes = int(tier_ratio * total_layer_nodes)
    if prog["tier_done"] > 0 and active_nodes == 0:
        active_nodes = 1
    active_nodes = min(active_nodes, total_layer_nodes - 1)

    tx = 334
    tw = 490
    inner_x = tx + 18

    # Monochrome terminal-green segmented progress bar (20 blocks) for current tier
    blocks = []
    num_blocks = 20
    filled = round(tier_ratio * num_blocks)
    if prog["tier_done"] > 0 and filled == 0:
        filled = 1
    bw = 15
    gap = 4
    bar_y = 124
    for i in range(num_blocks):
        bx = inner_x + i * (bw + gap)
        if i < filled:
            col = t["accent_bright"] if i == filled - 1 else t["accent_main"]
            cls = ' class="pulse"' if i == filled - 1 else ""
            blocks.append(f'<rect{cls} x="{bx}" y="{bar_y}" width="{bw}" height="11" rx="2" fill="{col}"/>')
        else:
            blocks.append(f'<rect x="{bx}" y="{bar_y}" width="{bw}" height="11" rx="2" fill="{t["track"]}"/>')

    # Embedded classic CMD console box below progress bar (always dark terminal interior)
    cmd_x = inner_x
    cmd_w = tw - 36
    cx = cmd_x + 12
    val_x = cx + 68
    right_x = cmd_x + cmd_w - 12

    cmd_lines = [
        (
            f'<text x="{cx}" y="168" style="font-size:10.5px;font-family:{MONO};">'
            f'<tspan style="fill:#4ade80;font-weight:700;">C:\\Users\\daniel&gt;</tspan>'
            f'<tspan dx="5" style="fill:#e4e8ec;">dev-status.exe --hypertree</tspan></text>'
        ),
        (
            f'<text x="{cx}" y="186" style="font-size:10.5px;font-weight:700;fill:#22c55e;font-family:{MONO};">[COMMITS]</text>'
            f'<text x="{val_x}" y="186" style="font-size:10.5px;fill:#d0d7de;font-family:{MONO};">{total}/{goal} total ({year_total} em {year_num}) | {repos} repos</text>'
        ),
        (
            f'<text x="{cx}" y="204" style="font-size:10.5px;font-weight:700;fill:#22c55e;font-family:{MONO};">[HYPTREE]</text>'
            f'<text x="{val_x}" y="204" style="font-size:10.5px;fill:#d0d7de;font-family:{MONO};">T{tier} ({active_nodes}/{total_layer_nodes} nós) | +{remaining} p/ expandir -&gt; {fmt_num(next_goal)}</text>'
        ),
    ]

    for idx, (date_str, repo_name, lang) in enumerate(recent[:3]):
        ry = 222 + idx * 18
        cmd_lines.append(
            f'<text x="{cx}" y="{ry}" style="font-size:10.5px;font-weight:700;fill:#4ade80;font-family:{MONO};">[RECENT ]</text>'
            f'<text x="{val_x}" y="{ry}" style="font-size:10.5px;fill:#e4e8ec;font-family:{MONO};">{escape(date_str)} {escape(trunc(repo_name, 26))}</text>'
            f'<text x="{right_x}" y="{ry}" text-anchor="end" style="font-size:10px;fill:#7a848e;font-family:{MONO};">[{escape(lang)}]</text>'
        )

    cmd_lines.append(
        f'<text x="{cx}" y="276" style="font-size:10.5px;font-weight:700;fill:#22c55e;font-family:{MONO};">[OFFLINE]</text>'
        f'<text x="{val_x}" y="276" style="font-size:10.5px;fill:#a5b0ba;font-family:{MONO};">guitarra · piano · games · fotografia · vôlei</text>'
    )
    cmd_lines.append(
        f'<text x="{cx}" y="295" style="font-size:10.5px;font-weight:700;fill:#4ade80;font-family:{MONO};">C:\\Users\\daniel&gt;</text>'
        f'<rect class="cursor" x="{cx + 102}" y="285" width="6.5" height="11" rx="1" fill="#4ade80"/>'
    )

    label = f"Card PCB Hiperárvore e Terminal de {args.name}: Tier {tier}, {total} de {goal} contribuições"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="336" viewBox="0 0 840 336" role="img" aria-label="{escape(label)}">
  <style>
    .pulse {{ animation: pulse 1.8s ease-in-out infinite; }}
    .cursor {{ animation: cursor 1.4s ease-in-out infinite; }}
    .pwr-blink {{ animation: pwr 2.6s ease-in-out infinite; }}
    .cpu-halo {{ animation: halo 2.4s ease-in-out infinite; }}
    .cpu-scan {{ stroke-dasharray: 22 78; animation: scan 3.2s linear infinite; }}
    .flow {{ stroke-dasharray: 12 88; animation: flow 2.8s linear infinite; opacity: 0.72; }}
    .fuse-line {{ stroke-dasharray: 100; stroke-dashoffset: 100; animation: fuse 3.0s ease-in-out infinite; }}
    .fuse-spark {{ stroke-dasharray: 9 100; stroke-dashoffset: 109; animation: spark 3.0s ease-in-out infinite; }}
    .eq-bar {{ animation: eq 1.4s ease-in-out infinite; }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.25; }} }}
    @keyframes cursor {{ 0%, 100% {{ opacity: 0.95; }} 50% {{ opacity: 0.15; }} }}
    @keyframes pwr {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.55; }} }}
    @keyframes halo {{ 0%, 100% {{ opacity: 0.14; stroke-width: 1.5; }} 50% {{ opacity: 0.52; stroke-width: 2.8; }} }}
    @keyframes scan {{ from {{ stroke-dashoffset: 100; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes flow {{ from {{ stroke-dashoffset: 100; }} to {{ stroke-dashoffset: 0; }} }}
    @keyframes fuse {{ 0% {{ stroke-dashoffset: 100; opacity: 0.9; }} 68% {{ stroke-dashoffset: 0; opacity: 1; }} 86% {{ stroke-dashoffset: 0; opacity: 0.95; }} 100% {{ stroke-dashoffset: 100; opacity: 0.2; }} }}
    @keyframes spark {{ 0% {{ stroke-dashoffset: 109; opacity: 1; }} 68% {{ stroke-dashoffset: 0; opacity: 1; }} 80% {{ stroke-dashoffset: -10; opacity: 0; }} 100% {{ stroke-dashoffset: -10; opacity: 0; }} }}
    @keyframes eq {{ 0%, 100% {{ transform: scaleY(0.65); }} 50% {{ transform: scaleY(1.22); }} }}
    @media (prefers-reduced-motion: reduce) {{
      .pulse, .cursor, .pwr-blink, .cpu-halo, .cpu-scan, .flow, .fuse-line, .fuse-spark, .eq-bar {{ animation: none; }}
      .fuse-line {{ stroke-dashoffset: 0; }}
    }}
  </style>
  <rect x="0.5" y="0.5" width="839" height="335" rx="12" fill="{t["bg"]}" stroke="{t["border"]}"/>
  {build_pcb_panel(total, prog)}

  <!-- Right Terminal Window -->
  <rect x="{tx}" y="16" width="{tw}" height="304" rx="8" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1.2"/>
  <path d="M {tx} 24 Q {tx} 16 {tx + 8} 16 L {tx + tw - 8} 16 Q {tx + tw} 16 {tx + tw} 24 L {tx + tw} 42 L {tx} 42 Z" fill="{t["header_bg"]}"/>
  <line x1="{tx}" y1="42" x2="{tx + tw}" y2="42" stroke="{t["border"]}" stroke-width="1"/>
  <rect x="{tx + 14}" y="25" width="8" height="8" rx="1.5" fill="{t["border"]}"/>
  <rect x="{tx + 28}" y="25" width="8" height="8" rx="1.5" fill="{t["border"]}"/>
  <rect x="{tx + 42}" y="25" width="8" height="8" rx="1.5" fill="{t["accent_main"]}"/>
  <text x="{tx + 62}" y="33" style="font-size:11px;fill:{t["sub"]};font-family:{MONO};">daniel@pucpr:~/perfil — bash</text>
  <text x="{tx + tw - 16}" y="33" text-anchor="end" style="font-size:10px;font-weight:700;fill:{t["accent_main"]};font-family:{MONO};">TIER {tier} · x2</text>

  <!-- Terminal Header -->
  <text x="{inner_x}" y="64" style="font-size:11px;fill:{t["accent_main"]};font-family:{MONO};">$ ./status --dev --hypertree</text>
  <text x="{inner_x}" y="90" style="font-size:20px;font-weight:700;fill:{t["text"]};font-family:{MONO};">{escape(args.name)}</text>
  <text x="{inner_x}" y="108" style="font-size:11.5px;fill:{t["sub"]};font-family:{MONO};">Full-Stack Dev · CC PUCPR (3º per.) · Téc. SENAI</text>

  <!-- Segmented Progress Bar -->
  {"".join(blocks)}
  <text x="{tx + tw - 18}" y="133" text-anchor="end" style="font-size:11px;font-weight:700;fill:{t["accent_bright"]};font-family:{MONO};">{pct:.1f}%</text>

  <!-- Embedded Classic CMD Console -->
  <rect x="{cmd_x}" y="148" width="{cmd_w}" height="158" rx="6" fill="#06080a" stroke="#1e262e" stroke-width="1"/>
  {chr(10).join("  " + line for line in cmd_lines)}
</svg>
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--user", required=True)
    ap.add_argument("--name", default="Daniel Bretzke")
    ap.add_argument("--goal", type=int, default=200)
    ap.add_argument("--contributions", type=int)
    ap.add_argument("--year-contributions", type=int, default=72)
    ap.add_argument("--year", type=int, default=2026)
    ap.add_argument("--repos", type=int)
    args = ap.parse_args()
    if args.contributions is not None and args.repos is not None:
        sample_recent = [
            ("10/09", "Trabalho_Final-Desenvolvimento_de_Sistemas", "CSS"),
            ("10/09", "Sala07-TDS", "HTML"),
            ("06/04", "ProjetoReact", "JavaScript"),
        ]
        stats = (args.contributions, args.year_contributions, args.year, args.repos, sample_recent)
    else:
        stats = fetch_stats(args.user, os.environ["GITHUB_TOKEN"])
    root, ext = os.path.splitext(args.out)
    for path, theme in ((args.out, DARK), (f"{root}-light{ext}", LIGHT)):
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(render(args, stats, theme))


if __name__ == "__main__":
    main()
