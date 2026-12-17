#!/usr/bin/env python3
"""Builds the profile graphics in one palette, light and dark, on transparent backgrounds.

cards.py            query GitHub (needs GITHUB_TOKEN) and draw stats, languages, activity, 3D
cards.py recolor    recolor the Pac-Man SVGs produced by the Pac-Man action
"""
import json, os, re, sys, urllib.request
from datetime import date
from html import escape
from pathlib import Path

USER = "CM-exe"
IMAGES = Path(__file__).resolve().parent.parent / "images"
OUT = IMAGES / "themed"
THEMES = {
    "light": dict(fg="#1f2328", mute="#59636e", line="#d0d7de", accent="#2563eb",
                  levels=["#e2e8f0", "#bfdbfe", "#60a5fa", "#2563eb", "#1e3a8a"], wall="#93a4bd"),
    "dark":  dict(fg="#f0f6fc", mute="#9198a1", line="#30363d", accent="#60a5fa",
                  levels=["#1c2534", "#1e3a8a", "#1d4ed8", "#3b82f6", "#93c5fd"], wall="#3b5b8f"),
}
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
QUERY = """query($u:String!){user(login:$u){
 followers{totalCount}
 contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}
 repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false){totalCount nodes{stargazerCount
  languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}}}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"u": USER}}).encode(),
        {"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    return body["data"]["user"]


def svg(w, h, t, body, label):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" role="img" aria-label="{label}">'
            f"<style>text{{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif;fill:{t['fg']}}}"
            f".m{{fill:{t['mute']};font-size:13px}}.h{{fill:{t['accent']};font-size:17px;font-weight:600}}</style>{body}</svg>")


def frame(w, h, t):
    return f'<rect x="1" y="1" width="{w-2}" height="{h-2}" rx="14" fill="none" stroke="{t["line"]}"/>'


def streaks(days):
    best = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        best = max(best, run)
    # A day that is still empty today does not break the current streak.
    tail = days[:-1] if days and not days[-1]["contributionCount"] else days
    current = 0
    for d in reversed(tail):
        if not d["contributionCount"]:
            break
        current += 1
    return current, best


def stats_card(u, days, t):
    repos = u["repositories"]
    current, best = streaks(days)
    items = [("Contributions (1 year)", u["contributionsCollection"]["contributionCalendar"]["totalContributions"]),
             ("Public repositories", repos["totalCount"]),
             ("Current streak (days)", current), ("Longest streak (days)", best),
             ("Stars earned", sum(n["stargazerCount"] for n in repos["nodes"])),
             ("Followers", u["followers"]["totalCount"])]
    body = frame(440, 210, t) + '<text class="h" x="24" y="36">GitHub stats</text>'
    for i, (name, value) in enumerate(items):
        x, y = 24 + (i % 2) * 208, 80 + (i // 2) * 48
        body += f'<text x="{x}" y="{y}" font-size="24" font-weight="700">{value}</text><text class="m" x="{x}" y="{y+19}">{name}</text>'
    return svg(440, 210, t, body, "GitHub stats")


def language_card(u, t):
    sizes, colors = {}, {}
    for repo in u["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            name = e["node"]["name"]
            sizes[name] = sizes.get(name, 0) + e["size"]
            colors[name] = e["node"]["color"] or t["mute"]
    top = sorted(sizes, key=sizes.get, reverse=True)[:6]
    total = sum(sizes[n] for n in top) or 1
    body = frame(440, 210, t) + '<text class="h" x="24" y="36">Top languages</text><clipPath id="c"><rect x="24" y="56" width="392" height="12" rx="6"/></clipPath>'
    x = 24.0
    for i, n in enumerate(top):
        width = 392 * sizes[n] / total
        body += f'<rect clip-path="url(#c)" x="{x:.2f}" y="56" width="{width:.2f}" height="12" fill="{colors[n]}"/>'
        x += width
        lx, ly = 24 + (i % 2) * 208, 104 + (i // 2) * 34
        body += (f'<circle cx="{lx+6}" cy="{ly-5}" r="6" fill="{colors[n]}"/>'
                 f'<text x="{lx+20}" y="{ly}" font-size="14">{escape(n)} <tspan class="m">{100*sizes[n]/total:.1f}%</tspan></text>')
    return svg(440, 210, t, body, "Top languages")


def activity_card(days, t):
    last = days[-31:]
    peak = max([d["contributionCount"] for d in last] + [1])
    pts = [(48 + i * 800 / max(len(last) - 1, 1), 180 - 120 * d["contributionCount"] / peak) for i, d in enumerate(last)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    body = frame(880, 220, t) + '<text class="h" x="24" y="36">Last 31 days</text>'
    for value, y in ((peak, 60), (0, 180)):
        body += f'<line x1="48" y1="{y}" x2="848" y2="{y}" stroke="{t["line"]}" stroke-dasharray="3 5"/><text class="m" x="38" y="{y+4}" text-anchor="end">{value}</text>'
    body += f'<polygon points="48,180 {line} {pts[-1][0]:.1f},180" fill="{t["accent"]}" opacity=".16"/>'
    body += f'<polyline points="{line}" fill="none" stroke="{t["accent"]}" stroke-width="2.5" stroke-linejoin="round"/>'
    for i in range(0, len(last), 5):
        body += f'<text class="m" x="{pts[i][0]:.1f}" y="204" text-anchor="middle">{date.fromisoformat(last[i]["date"]):%d %b}</text>'
    return svg(880, 220, t, body, "Contributions over the last 31 days")


def shade(color, f):
    return "#" + "".join(f"{int(int(color[i:i+2], 16) * f):02x}" for i in (1, 3, 5))


def iso_card(weeks, t):
    """weeks: list of lists of (weekday 0-6, level 0-4)."""
    bars = sorted(((w, d, lv) for w, week in enumerate(weeks) for d, lv in week), key=lambda b: (b[0] + b[1], b[0]))
    a, b = 13.4, 6.4  # half width and half height of a tile
    body = ""
    for w, d, lv in bars:
        x, y = 100 + (w - d) * a, 60 + (w + d) * b
        z, c = 3 + lv * 13, t["levels"][lv]
        top = f"{x},{y-z} {x+a},{y+b-z} {x},{y+2*b-z} {x-a},{y+b-z}"
        left = f"{x-a},{y+b-z} {x},{y+2*b-z} {x},{y+2*b} {x-a},{y+b}"
        right = f"{x+a},{y+b-z} {x},{y+2*b-z} {x},{y+2*b} {x+a},{y+b}"
        body += (f'<polygon points="{left}" fill="{shade(c, .82)}"/><polygon points="{right}" fill="{shade(c, .66)}"/>'
                 f'<polygon points="{top}" fill="{c}"/>')
    w, h = int(100 + len(weeks) * a + 30), int(60 + (len(weeks) + 7) * b + 20)
    return svg(w, h, t, body, "3D contribution graph")


def save(name, theme, content):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / f"{name}-{theme}.svg").write_text(content, encoding="utf-8")


def recolor():
    green = {"light": ["#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39"],
             "dark":  ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]}
    for theme, source, wall in (("light", "pacman.svg", "#000000"), ("dark", "pacman-dark.svg", "#ffffff")):
        path = IMAGES / source
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        text = re.sub(r'(<rect width="100%" height="100%" fill=)"#[0-9a-fA-F]{6}"', r'\1"none"', text, count=1)
        swap = dict(zip(green[theme], THEMES[theme]["levels"]))
        swap[wall] = THEMES[theme]["wall"]
        text = re.sub("|".join(swap), lambda m: swap[m.group()], text)
        save("pacman", theme, text)
        path.unlink() # remove the original file so that the action doesn't upload it


def main():
    if sys.argv[1:] == ["recolor"]:
        return recolor()
    u = fetch()
    weeks = u["contributionsCollection"]["contributionCalendar"]["weeks"]
    days = [d for w in weeks for d in w["contributionDays"]]
    cube = [[((date.fromisoformat(d["date"]).weekday() + 1) % 7, LEVELS.index(d["contributionLevel"]))
             for d in w["contributionDays"]] for w in weeks]
    for theme, t in THEMES.items():
        save("stats", theme, stats_card(u, days, t))
        save("languages", theme, language_card(u, t))
        save("activity", theme, activity_card(days, t))
        save("3d", theme, iso_card(cube, t))


if __name__ == "__main__":
    main()
