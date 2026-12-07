"""Expanding Quadrant-Balanced Organic PCB Hypertree + Dark Terminal Green SVG Card (pure stdlib).

Generates dark (card.svg) and light (card-light.svg) variants driven by real GitHub
contribution data and recently pushed public repositories.

Exponential Tier Progression (never caps, always asks for more):
  Tier 1:    0 ->  200  (12 balanced organic primary trunks, 3 per side)
  Tier 2:  200 ->  400  (+16 outward branches, 4 per quadrant)
  Tier 3:  400 ->  800  (+32 outward branches, 8 per quadrant)
  Tier 4:  800 -> 1600  (+48 outward branches, 12 per quadrant)
  Tier k: base * 2^(k-2) -> base * 2^(k-1)  (overclock rings + infinite expansion)
"""
import argparse
import datetime as dt
import json
import math
import os
import random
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

# 8 octilinear PCB grid directions: 0=E, 1=SE, 2=S, 3=SW, 4=W, 5=NW, 6=N, 7=NE
DIRS = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]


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


def get_quadrant(x, y):
    if x >= 0 and y < 0:
        return 0  # NE
    if x < 0 and y <= 0:
        return 1  # NW
    if x <= 0 and y > 0:
        return 2  # SW
    return 3      # SE


def simplify_collinear(pts):
    if len(pts) <= 2:
        return pts
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        x0, y0 = out[-1]
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        if (x1 - x0) * (y2 - y1) == (y1 - y0) * (x2 - x1):
            continue
        out.append(pts[i])
    out.append(pts[-1])
    return out


def generate_organic_pcb_tree(max_depth, seed=4327):
    """Deterministic, asymmetric, quadrant-balanced, strictly-outward PCB circuit tree."""
    rng = random.Random(seed)
    visual_depth = min(max_depth, 4)

    chip_half = 3
    occupied = {}
    used_diags = set()

    for x in range(-chip_half, chip_half + 1):
        for y in range(-chip_half, chip_half + 1):
            occupied[(x, y)] = -1

    def in_bounds(x, y, mx, my):
        return -mx <= x <= mx and -my <= y <= my

    def can_step(x, y, dx, dy, mx, my, allow_same_r=True):
        nx, ny = x + dx, y + dy
        if not in_bounds(nx, ny, mx, my):
            return False
        if (nx, ny) in occupied:
            return False
        # Strictly never grow inward toward the CPU
        r0 = x * x + y * y
        r1 = nx * nx + ny * ny
        if allow_same_r:
            if r1 < r0:
                return False
        else:
            if r1 <= r0:
                return False
        if dx != 0 and dy != 0:
            if (min(x, nx), min(y, ny)) in used_diags:
                return False
        return True

    def min_dist_to_others(nx, ny, ignore_cells):
        best_sq = 9999
        for (ox, oy) in occupied:
            if (ox, oy) in ignore_cells:
                continue
            dsq = (nx - ox) * (nx - ox) + (ny - oy) * (ny - oy)
            if dsq < best_sq:
                best_sq = dsq
                if best_sq <= 1:
                    break
        return math.sqrt(best_sq)

    def mark_step(x, y, dx, dy, bid):
        nx, ny = x + dx, y + dy
        occupied[(nx, ny)] = bid
        if dx != 0 and dy != 0:
            used_diags.add((min(x, nx), min(y, ny)))

    def grow_branch(bid, start_xy, init_dir, min_steps, max_steps, mx, my, anchor_xy=None, clearance_cap=3.4):
        pts = [start_xy]
        x, y = start_xy
        d = init_dir
        target_steps = rng.randint(min_steps, max_steps)
        straight_run = 0

        for step in range(target_steps):
            ignore = set(pts[-3:])
            if anchor_xy is not None:
                ignore.add(anchor_xy)

            candidates = []
            for turn in (0, -1, 1):
                nd = (d + turn) % 8
                dx, dy = DIRS[nd]
                if not can_step(x, y, dx, dy, mx, my, allow_same_r=(step > 0)):
                    continue
                nx, ny = x + dx, y + dy
                dist = min_dist_to_others(nx, ny, ignore)

                if dist < 1.35:
                    spacing_score = -5.0
                elif dist < 1.9:
                    spacing_score = -1.4
                else:
                    spacing_score = min(dist, clearance_cap) * 1.5

                score = 2.0 + spacing_score
                r0 = math.hypot(x, y)
                r1 = math.hypot(nx, ny)
                score += (r1 - r0) * 1.55

                if turn == 0:
                    score += 1.75 if straight_run < 3 else 0.45
                else:
                    score += 0.95 if straight_run >= 1 else 0.15
                if nd % 2 == 0:
                    score += 1.25
                else:
                    score += 0.35 if d % 2 == 0 else -0.45

                score += rng.uniform(-0.42, 0.42)
                candidates.append((score, nd, dx, dy, dist))

            if not candidates:
                break
            candidates.sort(key=lambda item: item[0], reverse=True)
            _, nd, dx, dy, best_dist = candidates[0]
            if step >= min_steps and best_dist < 1.35:
                break
            mark_step(x, y, dx, dy, bid)
            x, y = x + dx, y + dy
            pts.append((x, y))
            straight_run = (straight_run + 1) if nd == d else 0
            d = nd

        return pts, d

    layers = {}
    next_bid = 1

    # Tier 1: 12 balanced trunks (3 per side: N, E, S, W) grown in interleaved order
    t1_starts = [
        ((-2, -3), 6),
        ((2, -3),  6),
        ((3, -2),  0),
        ((3, 2),   0),
        ((2, 3),   2),
        ((-2, 3),  2),
        ((-3, 2),  4),
        ((-3, -2), 4),
        ((0, -3),  6),
        ((3, 0),   0),
        ((0, 3),   2),
        ((-3, 0),  4),
    ]

    t1_branches = []
    for idx, (sxy, sdir) in enumerate(t1_starts):
        dx, dy = DIRS[sdir]
        p1 = (sxy[0] + dx, sxy[1] + dy)
        bid = next_bid
        next_bid += 1
        occupied[p1] = bid
        t1_branches.append({
            "bid": bid,
            "depth": 1,
            "idx": idx,
            "sxy": sxy,
            "p1": p1,
            "sdir": sdir,
            "pts": [sxy, p1],
            "end_dir": sdir,
        })

    for br in t1_branches:
        sub_pts, end_dir = grow_branch(
            br["bid"], br["p1"], br["sdir"],
            min_steps=3, max_steps=5, mx=11, my=9,
            anchor_xy=br["sxy"], clearance_cap=3.6,
        )
        br["pts"] = [br["sxy"]] + sub_pts
        br["end_dir"] = end_dir
    layers[1] = t1_branches

    # Tiers 2..4: Quadrant-balanced round-robin sprouting (equal density across NE, NW, SW, SE)
    tier_configs = {
        2: {"per_quad": 4,  "min_s": 2, "max_s": 4, "mx": 15, "my": 12, "cap": 3.3},
        3: {"per_quad": 8,  "min_s": 2, "max_s": 4, "mx": 18, "my": 14, "cap": 2.8},
        4: {"per_quad": 12, "min_s": 1, "max_s": 3, "mx": 21, "my": 16, "cap": 2.3},
    }

    for d in range(2, visual_depth + 1):
        cfg = tier_configs[d]
        cur_branches = []

        quad_pools = {0: [], 1: [], 2: [], 3: []}
        for b in layers[d - 1]:
            tip = b["pts"][-1]
            q = get_quadrant(tip[0], tip[1])
            quad_pools[q].append((tip, b["end_dir"], 2))
        for prev_d in range(1, d):
            for b in layers[prev_d]:
                if len(b["pts"]) >= 4:
                    for k in range(2, len(b["pts"]) - 1):
                        pt = b["pts"][k]
                        ax, ay = b["pts"][k - 1]
                        ddx = 0 if pt[0] == ax else (1 if pt[0] > ax else -1)
                        ddy = 0 if pt[1] == ay else (1 if pt[1] > ay else -1)
                        ldir = DIRS.index((ddx, ddy)) if (ddx, ddy) in DIRS else 0
                        q = get_quadrant(pt[0], pt[1])
                        quad_pools[q].append((pt, ldir, 1))

        quad_counts = {0: 0, 1: 0, 2: 0, 3: 0}
        target_per_quad = cfg["per_quad"]

        for _ in range(target_per_quad * 4):
            progressed = False
            for q in (0, 1, 2, 3):
                if quad_counts[q] >= target_per_quad:
                    continue
                best_choice = None
                for (axy, adir, prio) in quad_pools[q]:
                    for t in (-1, 1, 0, -2, 2):
                        nd = (adir + t) % 8
                        dx, dy = DIRS[nd]
                        if not can_step(axy[0], axy[1], dx, dy, cfg["mx"], cfg["my"], allow_same_r=False):
                            continue
                        nx, ny = axy[0] + dx, axy[1] + dy
                        dist = min_dist_to_others(nx, ny, {axy})
                        if dist < 1.35:
                            continue
                        score = prio * 1.4 + min(dist, cfg["cap"]) * 1.8 + rng.uniform(-0.35, 0.35)
                        if t in (-1, 1):
                            score += 0.45
                        if best_choice is None or score > best_choice[0]:
                            best_choice = (score, axy, nd, dx, dy)

                if best_choice is not None:
                    _, axy, nd, dx, dy = best_choice
                    bid = next_bid
                    next_bid += 1
                    mark_step(axy[0], axy[1], dx, dy, bid)
                    p1 = (axy[0] + dx, axy[1] + dy)
                    sub_pts, end_dir = grow_branch(
                        bid, p1, nd, cfg["min_s"], cfg["max_s"], cfg["mx"], cfg["my"],
                        anchor_xy=axy, clearance_cap=cfg["cap"],
                    )
                    full_pts = [axy] + sub_pts
                    cur_branches.append({
                        "bid": bid,
                        "depth": d,
                        "idx": len(cur_branches),
                        "pts": full_pts,
                        "end_dir": end_dir,
                    })
                    quad_counts[q] += 1
                    progressed = True

            if not progressed or all(quad_counts[q] >= target_per_quad for q in (0, 1, 2, 3)):
                break

        layers[d] = cur_branches

    return layers, visual_depth


def build_pcb_panel(prog, layers, visual_depth):
    """Left panel: matte near-black PCB board with expanding organic PCB hypertree."""
    tier = prog["tier"]
    tier_ratio = prog["tier_ratio"]
    goal = prog["goal"]
    next_goal = prog["next_goal"]

    active_branches = layers[visual_depth]
    total_active_layer = max(len(active_branches), 1)
    active_count = int(tier_ratio * total_active_layer)
    if prog["tier_done"] > 0 and active_count == 0:
        active_count = 1
    active_count = min(active_count, total_active_layer - 1)

    cx, cy = 166.0, 152.0
    max_gx = max(abs(pt[0]) for d in range(1, visual_depth + 1) for b in layers[d] for pt in b["pts"])
    max_gy = max(abs(pt[1]) for d in range(1, visual_depth + 1) for b in layers[d] for pt in b["pts"])
    cell = min(124.0 / max(max_gx, 5.0), 94.0 / max(max_gy, 5.0), 10.0)

    def sx(gx):
        return cx + gx * cell

    def sy(gy):
        return cy + gy * cell

    dots = [f'<circle cx="{gx}" cy="{gy}" r="0.9" fill="#1b2127"/>' for gx in range(32, 312, 20) for gy in range(32, 312, 20)]
    holes = [
        f'<circle cx="{hx}" cy="{hy}" r="5.5" fill="#050708" stroke="#36404a" stroke-width="1.4"/><circle cx="{hx}" cy="{hy}" r="2" fill="#1b2229"/>'
        for hx, hy in ((30, 30), (302, 30), (30, 306), (302, 306))
    ]

    # Extra overclock perimeter frames for Tier 5+
    overclock_els = []
    if tier >= 5:
        for r_idx in range(min(tier - 4, 3)):
            pad = 4 + r_idx * 5
            overclock_els.append(
                f'<rect class="cpu-halo" x="{24 + pad}" y="{42 + pad}" width="{284 - 2*pad}" height="{220 - 2*pad}" rx="6" fill="none" stroke="#4ade80" stroke-width="0.9" stroke-dasharray="6 6" opacity="0.25"/>'
            )

    trace_els = []
    pad_els = []
    widths = {1: 2.0, 2: 1.55, 3: 1.25, 4: 1.0}
    pad_r = {1: 3.2, 2: 2.5, 3: 2.0, 4: 1.65}

    sprout_origins = set()
    for d in range(2, visual_depth + 1):
        for b in layers[d]:
            sprout_origins.add(b["pts"][0])

    for d in range(1, visual_depth + 1):
        sw = widths[d]
        pr = pad_r[d]
        is_completed = d < visual_depth

        for idx, br in enumerate(layers[d]):
            simp = simplify_collinear(br["pts"])
            path_d = " ".join(
                (f"M {sx(px):.1f} {sy(py):.1f}" if i == 0 else f"L {sx(px):.1f} {sy(py):.1f}")
                for i, (px, py) in enumerate(simp)
            )
            tip_grid = br["pts"][-1]
            x1, y1 = sx(tip_grid[0]), sy(tip_grid[1])

            if is_completed:
                is_on, is_curr = True, False
            else:
                is_on = idx < active_count
                is_curr = idx == active_count

            if is_on:
                col = "#22c55e" if d % 2 == 1 else "#4ade80"
                trace_els.append(
                    f'<path d="{path_d}" fill="none" stroke="{col}" stroke-width="{sw:.2f}" stroke-linecap="round" stroke-linejoin="round" opacity="0.88"/>'
                )
                if d <= 2 or idx % 2 == 0:
                    delay = f"{((d * 0.55 + idx * 0.27) % 3.0):.2f}s"
                    trace_els.append(
                        f'<path class="flow" d="{path_d}" pathLength="100" fill="none" stroke="#bbf7d0" stroke-width="{sw:.2f}" stroke-linecap="round" stroke-linejoin="round" style="animation-delay:{delay};"/>'
                    )
                if tip_grid in sprout_origins:
                    pad_els.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{pr * 1.15:.1f}" fill="#080a0c" stroke="#4ade80" stroke-width="1.3"/>')
                    pad_els.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{pr * 0.45:.1f}" fill="#4ade80"/>')
                else:
                    pad_els.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{pr * 1.85:.1f}" fill="{col}" opacity="0.22"/>')
                    pad_els.append(f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{pr:.1f}" fill="{col}"/>')
            elif is_curr:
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
                trace_els.append(
                    f'<path d="{path_d}" fill="none" stroke="#1c232a" stroke-width="{max(sw * 0.85, 0.8):.2f}" stroke-linecap="round" stroke-linejoin="round"/>'
                )
                pad_els.append(
                    f'<circle cx="{x1:.1f}" cy="{y1:.1f}" r="{max(pr * 0.88, 1.3):.1f}" fill="#0a0d10" stroke="#2f3842" stroke-width="1.1"/>'
                )

    chip_s = max(cell * 6.0, 38.0)
    half_c = chip_s / 2.0
    cx0, cy0 = cx - half_c, cy - half_c
    pins = []
    for i in range(3):
        off = (i - 1) * (chip_s * 0.28)
        pins.append(f'<rect x="{cx0 - 4.5:.1f}" y="{cy + off - 1.5:.1f}" width="4.5" height="3" rx="0.8" fill="#5b6670"/>')
        pins.append(f'<rect x="{cx0 + chip_s:.1f}" y="{cy + off - 1.5:.1f}" width="4.5" height="3" rx="0.8" fill="#5b6670"/>')
        pins.append(f'<rect x="{cx + off - 1.5:.1f}" y="{cy0 - 4.5:.1f}" width="3" height="4.5" rx="0.8" fill="#5b6670"/>')
        pins.append(f'<rect x="{cx + off - 1.5:.1f}" y="{cy0 + chip_s:.1f}" width="3" height="4.5" rx="0.8" fill="#5b6670"/>')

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
  <!-- PCB Left Panel (fixed near-black, expanding organic PCB hypertree) -->
  <rect x="16" y="16" width="300" height="304" rx="8" fill="#080a0c" stroke="#1f262d" stroke-width="1.2"/>
  {"".join(dots)}
  {"".join(holes)}
  <text x="46" y="34" style="font-size:9px;fill:#67727d;font-family:{MONO};letter-spacing:0.8px;">PCB // HYPER-T{tier}</text>
  <text class="pwr-blink" x="286" y="34" text-anchor="end" style="font-size:9px;fill:#22c55e;font-family:{MONO};">{pwr_text}</text>
  {"".join(overclock_els)}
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
  <text x="44" y="294" style="font-size:9px;font-weight:700;fill:#4ade80;font-family:{MONO};">{int(tier_ratio * 100)}% · META {fmt_num(goal)}</text>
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

    layers, visual_depth = generate_organic_pcb_tree(tier, seed=4327)
    total_layer_nodes = max(len(layers[visual_depth]), 1)
    active_nodes = int(tier_ratio * total_layer_nodes)
    if prog["tier_done"] > 0 and active_nodes == 0:
        active_nodes = 1
    active_nodes = min(active_nodes, total_layer_nodes - 1)

    tx = 334
    tw = 490
    inner_x = tx + 18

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
  {build_pcb_panel(prog, layers, visual_depth)}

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
    ap.add_argument("--year-contributions", type=int, default=73)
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
