"""PCB Circuit + Dark Terminal Green Animated SVG Card Generator (pure stdlib).

Generates dark (card.svg) and light (card-light.svg) variants driven by real GitHub
contribution data and recently pushed public repositories.
"""
import argparse
import datetime as dt
import json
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
    req.add_header("User-Agent", "profile-card-pcb")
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


def build_pcb_panel(done, goal):
    """Left panel: matte near-black PCB board with animated CPU, fuse trace, and signal bars."""
    ratio = min(done / goal, 1.0)
    active_nodes = int(ratio * 10)
    if done > 0 and active_nodes == 0:
        active_nodes = 1

    # Paths always start at the MCU chip and flow outward to the LED pad (for fuse animation direction)
    traces = [
        ("M 134 130 L 96 130 L 78 112 L 48 112", 48, 112, "#22c55e", "T01"),
        ("M 134 144 L 88 144 L 68 144 L 48 144", 48, 144, "#22c55e", "T02"),
        ("M 134 158 L 96 158 L 78 176 L 48 176", 48, 176, "#22c55e", "T03"),
        ("M 148 122 L 148 90 L 116 70 L 88 70", 88, 70, "#4ade80", "T04"),
        ("M 166 122 L 166 70", 166, 70, "#4ade80", "T05"),
        ("M 184 122 L 184 90 L 216 70 L 244 70", 244, 70, "#4ade80", "T06"),
        ("M 198 130 L 236 130 L 254 112 L 284 112", 284, 112, "#22c55e", "T07"),
        ("M 198 144 L 284 144", 284, 144, "#22c55e", "T08"),
        ("M 198 158 L 236 158 L 254 176 L 284 176", 284, 176, "#4ade80", "T09"),
        ("M 166 188 L 166 234 L 210 234 L 244 234", 244, 234, "#86efac", "T10"),
    ]

    dots = []
    for gx in range(32, 312, 20):
        for gy in range(32, 312, 20):
            dots.append(f'<circle cx="{gx}" cy="{gy}" r="0.9" fill="#1b2127"/>')

    holes = []
    for hx, hy in ((30, 30), (302, 30), (30, 306), (302, 306)):
        holes.append(
            f'<circle cx="{hx}" cy="{hy}" r="6" fill="#050708" stroke="#36404a" stroke-width="1.5"/>'
            f'<circle cx="{hx}" cy="{hy}" r="2.2" fill="#1b2229"/>'
        )

    trace_els = []
    for idx, (path_d, lx, ly, col, lbl) in enumerate(traces):
        is_on = idx < active_nodes
        is_current = idx == min(active_nodes, 9) and done < goal
        if is_on:
            # Solid lit trace + subtle traveling energy packet
            trace_els.append(
                f'<path d="{path_d}" fill="none" stroke="{col}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" opacity="0.85"/>'
            )
            delay = f"{(idx * 0.45):.2f}s"
            trace_els.append(
                f'<path class="flow" d="{path_d}" pathLength="100" fill="none" stroke="#bbf7d0" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" style="animation-delay:{delay};"/>'
            )
            trace_els.append(f'<circle cx="{lx}" cy="{ly}" r="7" fill="{col}" opacity="0.20"/>')
            trace_els.append(f'<circle cx="{lx}" cy="{ly}" r="3.5" fill="{col}"/>')
        elif is_current:
            # Unlit base trace + burning fuse line + bright spark tip traveling from CPU to LED
            trace_els.append(
                f'<path d="{path_d}" fill="none" stroke="#20272e" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>'
            )
            trace_els.append(
                f'<path class="fuse-line" d="{path_d}" pathLength="100" fill="none" stroke="#4ade80" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
            )
            trace_els.append(
                f'<path class="fuse-spark" d="{path_d}" pathLength="100" fill="none" stroke="#dcfce7" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round"/>'
            )
            trace_els.append(f'<circle class="pulse" cx="{lx}" cy="{ly}" r="8" fill="#86efac" opacity="0.32"/>')
            trace_els.append(f'<circle class="pulse" cx="{lx}" cy="{ly}" r="3.6" fill="#86efac"/>')
        else:
            trace_els.append(
                f'<path d="{path_d}" fill="none" stroke="#20272e" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round"/>'
            )
            trace_els.append(f'<circle cx="{lx}" cy="{ly}" r="3.3" fill="#0b0e11" stroke="#303942" stroke-width="1.3"/>')
        ty = ly - 7 if ly < 210 else ly + 13
        trace_els.append(f'<text x="{lx}" y="{ty}" text-anchor="middle" style="font-size:8px;fill:#5d6873;font-family:{MONO};">{lbl}</text>')

    pins = []
    for py in (130, 144, 158, 172):
        pins.append(f'<rect x="128" y="{py - 2}" width="6" height="4" rx="1" fill="#5b6670"/>')
        pins.append(f'<rect x="198" y="{py - 2}" width="6" height="4" rx="1" fill="#5b6670"/>')
    for px in (148, 166, 184):
        pins.append(f'<rect x="{px - 2}" y="116" width="4" height="6" rx="1" fill="#5b6670"/>')
        pins.append(f'<rect x="{px - 2}" y="186" width="4" height="6" rx="1" fill="#5b6670"/>')

    wave_bars = []
    heights = [5, 11, 8, 16, 12, 19, 10, 14, 7, 12, 6]
    for i, h in enumerate(heights):
        bx = 44 + i * 7
        by = 250 - h // 2
        c = "#22c55e" if i % 2 == 0 else "#15803d"
        delay = f"{(i * 0.14):.2f}s"
        wave_bars.append(
            f'<rect class="eq-bar" x="{bx}" y="{by}" width="3.5" height="{h}" rx="1.5" fill="{c}" style="transform-box:fill-box;transform-origin:center;animation-delay:{delay};"/>'
        )

    return f'''
  <!-- PCB Left Panel (fixed near-black) -->
  <rect x="16" y="16" width="300" height="304" rx="8" fill="#080a0c" stroke="#1f262d" stroke-width="1.2"/>
  {"".join(dots)}
  {"".join(holes)}
  <text x="48" y="34" style="font-size:9px;fill:#67727d;font-family:{MONO};letter-spacing:1px;">PCB // DB-DEV-03</text>
  <text class="pwr-blink" x="284" y="34" text-anchor="end" style="font-size:9px;fill:#22c55e;font-family:{MONO};">PWR: ON</text>
  {"".join(trace_els)}
  {"".join(pins)}
  <!-- Central MCU Chip (animated heartbeat glow + scanning ring) -->
  <rect class="cpu-halo" x="130" y="118" width="72" height="72" rx="9" fill="none" stroke="#22c55e" stroke-width="2" opacity="0.28"/>
  <rect class="cpu-border" x="134" y="122" width="64" height="64" rx="6" fill="#11161b" stroke="#22c55e" stroke-width="1.6"/>
  <rect x="140" y="128" width="52" height="52" rx="3" fill="#090c0f" stroke="#1e272e" stroke-width="1"/>
  <rect class="cpu-scan" x="140" y="128" width="52" height="52" rx="3" pathLength="100" fill="none" stroke="#4ade80" stroke-width="1.4"/>
  <circle class="pulse" cx="145" cy="133" r="2.2" fill="#4ade80"/>
  <text x="166" y="153" text-anchor="middle" style="font-size:10px;font-weight:700;fill:#e4e8ec;font-family:{MONO};">DB-MCU</text>
  <text x="166" y="166" text-anchor="middle" style="font-size:8px;fill:#4ade80;font-family:{MONO};">{active_nodes}/10 ON</text>
  <!-- Bottom silkscreen -->
  <text x="44" y="231" style="font-size:8px;fill:#5d6873;font-family:{MONO};">AMP // SIGNAL</text>
  {"".join(wave_bars)}
  <text x="284" y="286" text-anchor="end" style="font-size:9px;fill:#6e7985;font-family:{MONO};">PUCPR · SENAI</text>
  <text x="46" y="286" style="font-size:9px;font-weight:700;fill:#4ade80;font-family:{MONO};">&gt;&gt; {int(ratio * 100)}% ENERGIZED</text>
'''


def render(args, stats, t):
    total, year_total, year_num, repos, recent = stats
    done = min(total, args.goal)
    pct = (done / args.goal) * 100
    active_nodes = int((done / args.goal) * 10)
    if done > 0 and active_nodes == 0:
        active_nodes = 1

    tx = 334
    tw = 490
    inner_x = tx + 18

    # Monochrome terminal-green segmented progress bar (20 blocks)
    blocks = []
    num_blocks = 20
    filled = round((done / args.goal) * num_blocks)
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
            f'<tspan dx="5" style="fill:#e4e8ec;">dev-status.exe</tspan></text>'
        ),
        (
            f'<text x="{cx}" y="186" style="font-size:10.5px;font-weight:700;fill:#22c55e;font-family:{MONO};">[COMMITS]</text>'
            f'<text x="{val_x}" y="186" style="font-size:10.5px;fill:#d0d7de;font-family:{MONO};">{total}/{args.goal} total ({year_total} em {year_num}) | {repos} repos</text>'
        ),
        (
            f'<text x="{cx}" y="204" style="font-size:10.5px;font-weight:700;fill:#22c55e;font-family:{MONO};">[CIRCUIT]</text>'
            f'<text x="{val_x}" y="204" style="font-size:10.5px;fill:#d0d7de;font-family:{MONO};">{active_nodes}/10 trilhas ativas | faltam {max(args.goal - total, 0)} para {args.goal}</text>'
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

    label = f"Card PCB e Terminal de {args.name}: {total} de {args.goal} contribuições"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="336" viewBox="0 0 840 336" role="img" aria-label="{escape(label)}">
  <style>
    .pulse {{ animation: pulse 1.8s ease-in-out infinite; }}
    .cursor {{ animation: cursor 1.4s ease-in-out infinite; }}
    .pwr-blink {{ animation: pwr 2.6s ease-in-out infinite; }}
    .cpu-halo {{ animation: halo 2.4s ease-in-out infinite; }}
    .cpu-scan {{ stroke-dasharray: 22 78; animation: scan 3.2s linear infinite; }}
    .flow {{ stroke-dasharray: 12 88; animation: flow 2.8s linear infinite; opacity: 0.75; }}
    .fuse-line {{ stroke-dasharray: 100; stroke-dashoffset: 100; animation: fuse 3.0s ease-in-out infinite; }}
    .fuse-spark {{ stroke-dasharray: 9 100; stroke-dashoffset: 109; animation: spark 3.0s ease-in-out infinite; }}
    .eq-bar {{ animation: eq 1.4s ease-in-out infinite; }}
    @keyframes pulse {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.25; }} }}
    @keyframes cursor {{ 0%, 100% {{ opacity: 0.95; }} 50% {{ opacity: 0.15; }} }}
    @keyframes pwr {{ 0%, 100% {{ opacity: 1; }} 50% {{ opacity: 0.55; }} }}
    @keyframes halo {{ 0%, 100% {{ opacity: 0.14; stroke-width: 1.5; }} 50% {{ opacity: 0.52; stroke-width: 3; }} }}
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
  {build_pcb_panel(done, args.goal)}

  <!-- Right Terminal Window -->
  <rect x="{tx}" y="16" width="{tw}" height="304" rx="8" fill="{t["surface"]}" stroke="{t["border"]}" stroke-width="1.2"/>
  <path d="M {tx} 24 Q {tx} 16 {tx + 8} 16 L {tx + tw - 8} 16 Q {tx + tw} 16 {tx + tw} 24 L {tx + tw} 42 L {tx} 42 Z" fill="{t["header_bg"]}"/>
  <line x1="{tx}" y1="42" x2="{tx + tw}" y2="42" stroke="{t["border"]}" stroke-width="1"/>
  <rect x="{tx + 14}" y="25" width="8" height="8" rx="1.5" fill="{t["border"]}"/>
  <rect x="{tx + 28}" y="25" width="8" height="8" rx="1.5" fill="{t["border"]}"/>
  <rect x="{tx + 42}" y="25" width="8" height="8" rx="1.5" fill="{t["accent_main"]}"/>
  <text x="{tx + 62}" y="33" style="font-size:11px;fill:{t["sub"]};font-family:{MONO};">daniel@pucpr:~/perfil — bash</text>

  <!-- Terminal Header -->
  <text x="{inner_x}" y="64" style="font-size:11px;fill:{t["accent_main"]};font-family:{MONO};">$ ./status --dev --recent</text>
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
    ap.add_argument("--year-contributions", type=int, default=62)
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
