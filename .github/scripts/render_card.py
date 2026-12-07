"""PCB Circuit + Dark Terminal Green Animated SVG Card Generator (pure stdlib).

Uses native SVG SMIL animations (<animate>, <animateMotion>) so animations run reliably
inside GitHub <img> tags across browsers.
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


def polyline_len(pts):
    return sum(math.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(pts, pts[1:]))


def points_to_path(pts):
    return "M " + " L ".join(f"{x} {y}" for x, y in pts)


def build_pcb_panel(done, goal):
    """Left panel: matte near-black PCB board with SMIL-animated CPU, burning fuse trace, and live EQ."""
    ratio = min(done / goal, 1.0)
    active_nodes = int(ratio * 10)
    if done > 0 and active_nodes == 0:
        active_nodes = 1

    # Each trace: (points list starting at MCU -> ending at LED, color, label)
    traces = [
        ([(134, 130), (96, 130), (78, 112), (48, 112)], "#22c55e", "T01"),
        ([(134, 144), (88, 144), (48, 144)], "#22c55e", "T02"),
        ([(134, 158), (96, 158), (78, 176), (48, 176)], "#22c55e", "T03"),
        ([(148, 122), (148, 90), (116, 70), (88, 70)], "#4ade80", "T04"),
        ([(166, 122), (166, 70)], "#4ade80", "T05"),
        ([(184, 122), (184, 90), (216, 70), (244, 70)], "#4ade80", "T06"),
        ([(198, 130), (236, 130), (254, 112), (284, 112)], "#22c55e", "T07"),
        ([(198, 144), (284, 144)], "#22c55e", "T08"),
        ([(198, 158), (236, 158), (254, 176), (284, 176)], "#4ade80", "T09"),
        ([(166, 188), (166, 234), (244, 234)], "#86efac", "T10"),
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
    for idx, (pts, col, lbl) in enumerate(traces):
        path_d = points_to_path(pts)
        length = round(polyline_len(pts), 1)
        lx, ly = pts[-1]
        is_on = idx < active_nodes
        is_current = idx == min(active_nodes, 9) and done < goal

        if is_on:
            # Solid lit green trace + traveling energy spark via SMIL
            trace_els.append(
                f'<path d="{path_d}" fill="none" stroke="{col}" stroke-width="2.1" stroke-linecap="round" stroke-linejoin="round" opacity="0.82"/>'
            )
            begin = f"{(idx * 0.4):.1f}s"
            trace_els.append(
                f'<circle cx="-20" cy="-20" r="2.2" fill="#bbf7d0" opacity="0.85">'
                f'<animateMotion path="{path_d}" dur="2.6s" begin="{begin}" repeatCount="indefinite"/>'
                f'</circle>'
            )
            trace_els.append(f'<circle cx="{lx}" cy="{ly}" r="7" fill="{col}" opacity="0.22"/>')
            trace_els.append(f'<circle cx="{lx}" cy="{ly}" r="3.5" fill="{col}"/>')
        elif is_current:
            # Unlit dark trace + burning gunpowder fuse lighting up progressively + spark at tip
            trace_els.append(
                f'<path d="{path_d}" fill="none" stroke="#20272e" stroke-width="2.0" stroke-linecap="round" stroke-linejoin="round"/>'
            )
            trace_els.append(
                f'<path d="{path_d}" fill="none" stroke="#4ade80" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round" '
                f'stroke-dasharray="{length}" stroke-dashoffset="{length}">'
                f'<animate attributeName="stroke-dashoffset" values="{length};0;0;{length}" keyTimes="0;0.72;0.90;1" dur="2.8s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="0.95;1;1;0.15" keyTimes="0;0.72;0.90;1" dur="2.8s" repeatCount="indefinite"/>'
                f'</path>'
            )
            # Bright burning spark traveling right at the leading edge of the fuse
            trace_els.append(
                f'<circle r="5.5" fill="#4ade80" opacity="0.45">'
                f'<animateMotion path="{path_d}" keyPoints="0;1;1;0" keyTimes="0;0.72;0.90;1" calcMode="linear" dur="2.8s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="0.5;0.6;0;0" keyTimes="0;0.72;0.76;1" dur="2.8s" repeatCount="indefinite"/>'
                f'</circle>'
            )
            trace_els.append(
                f'<circle r="2.8" fill="#ffffff">'
                f'<animateMotion path="{path_d}" keyPoints="0;1;1;0" keyTimes="0;0.72;0.90;1" calcMode="linear" dur="2.8s" repeatCount="indefinite"/>'
                f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.72;0.76;1" dur="2.8s" repeatCount="indefinite"/>'
                f'</circle>'
            )
            # Target LED lights up when fuse reaches it
            trace_els.append(
                f'<circle cx="{lx}" cy="{ly}" r="8.5" fill="#4ade80" opacity="0.15">'
                f'<animate attributeName="opacity" values="0.12;0.12;0.55;0.12" keyTimes="0;0.70;0.82;1" dur="2.8s" repeatCount="indefinite"/>'
                f'</circle>'
            )
            trace_els.append(
                f'<circle cx="{lx}" cy="{ly}" r="3.6" fill="#86efac">'
                f'<animate attributeName="fill" values="#303942;#303942;#86efac;#4ade80" keyTimes="0;0.70;0.76;1" dur="2.8s" repeatCount="indefinite"/>'
                f'</circle>'
            )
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

    # Live Spotify-style audio equalizer bars (SMIL height + y centered at y=250)
    wave_bars = []
    bar_specs = [
        (4, 16, 0.78),
        (7, 22, 0.64),
        (5, 18, 0.92),
        (8, 26, 0.71),
        (6, 20, 0.85),
        (9, 28, 0.62),
        (5, 22, 0.88),
        (7, 24, 0.74),
        (4, 17, 0.95),
        (6, 21, 0.69),
        (4, 14, 0.83),
    ]
    cy = 250
    for i, (h_min, h_max, dur) in enumerate(bar_specs):
        bx = 44 + i * 7
        h_mid = (h_min + h_max) // 2
        y_min = cy - h_min / 2
        y_max = cy - h_max / 2
        y_mid = cy - h_mid / 2
        c = "#4ade80" if i % 3 == 0 else ("#22c55e" if i % 2 == 0 else "#16a34a")
        begin = f"{(i * 0.11):.2f}s"
        wave_bars.append(
            f'<rect x="{bx}" y="{y_mid:.1f}" width="3.8" height="{h_mid}" rx="1.8" fill="{c}">'
            f'<animate attributeName="height" values="{h_min};{h_max};{h_mid};{h_min + 3};{h_min}" dur="{dur}s" begin="{begin}" repeatCount="indefinite"/>'
            f'<animate attributeName="y" values="{y_min:.1f};{y_max:.1f};{y_mid:.1f};{cy - (h_min + 3) / 2:.1f};{y_min:.1f}" dur="{dur}s" begin="{begin}" repeatCount="indefinite"/>'
            f'</rect>'
        )

    pct_int = int(ratio * 100)
    return f'''
  <!-- PCB Left Panel (fixed near-black) -->
  <rect x="16" y="16" width="300" height="304" rx="8" fill="#080a0c" stroke="#1f262d" stroke-width="1.2"/>
  {"".join(dots)}
  {"".join(holes)}
  <text x="48" y="34" style="font-size:9px;fill:#67727d;font-family:{MONO};letter-spacing:1px;">PCB // DB-DEV-03</text>
  <text x="284" y="34" text-anchor="end" style="font-size:9px;fill:#22c55e;font-family:{MONO};">PWR: ON<animate attributeName="opacity" values="1;0.45;1" dur="2.2s" repeatCount="indefinite"/></text>
  {"".join(trace_els)}
  {"".join(pins)}
  <!-- Central MCU Chip (SMIL animated glow + scanning ring + blinking LED) -->
  <rect x="130" y="118" width="72" height="72" rx="9" fill="none" stroke="#22c55e" stroke-width="2" stroke-opacity="0.25">
    <animate attributeName="stroke-opacity" values="0.12;0.75;0.12" dur="2.0s" repeatCount="indefinite"/>
    <animate attributeName="stroke-width" values="1.4;3.2;1.4" dur="2.0s" repeatCount="indefinite"/>
  </rect>
  <rect x="134" y="122" width="64" height="64" rx="6" fill="#11161b" stroke="#22c55e" stroke-width="1.6"/>
  <rect x="140" y="128" width="52" height="52" rx="3" fill="#090c0f" stroke="#1e272e" stroke-width="1"/>
  <rect x="140" y="128" width="52" height="52" rx="3" fill="none" stroke="#4ade80" stroke-width="1.6" stroke-dasharray="36 172" stroke-dashoffset="208">
    <animate attributeName="stroke-dashoffset" from="208" to="0" dur="2.2s" repeatCount="indefinite"/>
  </rect>
  <circle cx="145" cy="133" r="2.2" fill="#4ade80">
    <animate attributeName="opacity" values="1;0.15;1" dur="1.1s" repeatCount="indefinite"/>
  </circle>
  <text x="166" y="153" text-anchor="middle" style="font-size:10px;font-weight:700;fill:#e4e8ec;font-family:{MONO};">DB-MCU</text>
  <text x="166" y="166" text-anchor="middle" style="font-size:8px;fill:#4ade80;font-family:{MONO};">{active_nodes}/10 ON</text>
  <!-- Bottom silkscreen: live EQ + moving ENERGIZED text -->
  <text x="44" y="231" style="font-size:8px;fill:#5d6873;font-family:{MONO};">AMP // SIGNAL</text>
  {"".join(wave_bars)}
  <text x="284" y="286" text-anchor="end" style="font-size:9px;fill:#6e7985;font-family:{MONO};">PUCPR · SENAI</text>
  <text x="44" y="286" style="font-size:9px;font-weight:700;fill:#4ade80;font-family:{MONO};">&gt;&gt; {pct_int}% ENERGIZED<animate attributeName="x" values="44;68;44" dur="2.8s" repeatCount="indefinite"/><animate attributeName="opacity" values="1;0.65;1" dur="2.8s" repeatCount="indefinite"/></text>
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
            if i == filled - 1:
                blocks.append(
                    f'<rect x="{bx}" y="{bar_y}" width="{bw}" height="11" rx="2" fill="{col}">'
                    f'<animate attributeName="opacity" values="1;0.3;1" dur="1.4s" repeatCount="indefinite"/>'
                    f'</rect>'
                )
            else:
                blocks.append(f'<rect x="{bx}" y="{bar_y}" width="{bw}" height="11" rx="2" fill="{col}"/>')
        else:
            blocks.append(f'<rect x="{bx}" y="{bar_y}" width="{bw}" height="11" rx="2" fill="{t["track"]}"/>')

    def kv(y, key, val, val_color=None):
        vc = val_color or t["text"]
        return (
            f'<text x="{inner_x}" y="{y}" style="font-size:11.5px;font-weight:700;fill:{t["key"]};font-family:{MONO};">{escape(key)}</text>'
            f'<text x="{inner_x + 128}" y="{y}" style="font-size:11.5px;fill:{vc};font-family:{MONO};">{escape(val)}</text>'
        )

    rows = [
        kv(166, "CONTRIBUIÇÕES", f"{total} de {args.goal} ({year_total} em {year_num})"),
        kv(186, "CIRCUITO", f"{active_nodes}/10 trilhas ativas · {repos} repos públicos", t["accent_bright"]),
        kv(206, "OFFLINE MODE", "Guitarra · Piano · Games · Foto · Vôlei"),
    ]

    recent_els = []
    for idx, (date_str, repo_name, lang) in enumerate(recent[:3]):
        ry = 258 + idx * 20
        dot_col = t["accent_bright"] if idx == 0 else (t["accent_main"] if idx == 1 else t["accent_dim"])
        recent_els.append(f'<circle cx="{inner_x + 4}" cy="{ry - 4}" r="3" fill="{dot_col}"/>')
        recent_els.append(
            f'<text x="{inner_x + 15}" y="{ry}" style="font-size:11px;fill:{t["sub"]};font-family:{MONO};">{escape(date_str)}</text>'
        )
        recent_els.append(
            f'<text x="{inner_x + 62}" y="{ry}" style="font-size:11px;font-weight:700;fill:{t["text"]};font-family:{MONO};">{escape(trunc(repo_name, 32))}</text>'
        )
        recent_els.append(
            f'<text x="{tx + tw - 18}" y="{ry}" text-anchor="end" style="font-size:10.5px;fill:{t["sub"]};font-family:{MONO};">[{escape(lang)}]</text>'
        )

    label = f"Card PCB e Terminal de {args.name}: {total} de {args.goal} contribuições"
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="840" height="336" viewBox="0 0 840 336" role="img" aria-label="{escape(label)}">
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
  <line x1="{inner_x}" y1="146" x2="{tx + tw - 18}" y2="146" stroke="{t["border"]}" stroke-width="1" stroke-dasharray="3,3"/>

  <!-- Telemetry Rows -->
  {chr(10).join("  " + r for r in rows)}

  <!-- Recent Uploads Section -->
  <line x1="{inner_x}" y1="220" x2="{tx + tw - 18}" y2="220" stroke="{t["border"]}" stroke-width="1" stroke-dasharray="3,3"/>
  <text x="{inner_x}" y="238" style="font-size:10.5px;font-weight:700;fill:{t["accent_main"]};font-family:{MONO};">$ git log --recent-uploads -n 3</text>
  {chr(10).join("  " + r for r in recent_els)}
</svg>
'''


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--user", required=True)
    ap.add_argument("--name", default="Daniel Bretzke")
    ap.add_argument("--goal", type=int, default=200)
    ap.add_argument("--contributions", type=int)
    ap.add_argument("--year-contributions", type=int, default=67)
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
