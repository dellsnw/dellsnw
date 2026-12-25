"""Builds the profile cards in assets/ from config.json and public GitHub data.

Run: python cards/build.py   (standard library only)
"""
import datetime as dt
import html
import json
import os
import random
import re
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
OUT = HERE.parent / "assets"
CFG = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
ICONS = json.loads((HERE / "icons.json").read_text(encoding="utf-8"))
PORTRAIT = json.loads((HERE / "portrait.json").read_text(encoding="utf-8"))
USER = CFG["username"]
W = 840
BULAN = "Jan Feb Mar Apr Mei Jun Jul Agu Sep Okt Nov Des".split()

THEMES = {
    "dark": dict(bg="#1a0a11", line="#43182a", tile="#2b101b", text="#ffe9f0", dim="#b98a9b",
                 accent="#ff7fab", ramp=["#33131f", "#6b1a3a", "#a32a5a", "#e0558c", "#ffc4da"]),
    "light": dict(bg="#fff6f9", line="#f3c9d8", tile="#fde6ee", text="#4a1026", dim="#8f5a6d",
                  accent="#a32a5a", ramp=["#fadfe8", "#f2aec6", "#dc6f98", "#a8325f", "#6b1434"]),
}

FONT = {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01111 10000 10000 10000 10000 10000 01111", "D": "11100 10010 10001 10001 10001 10010 11100",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "G": "01111 10000 10000 10011 10001 10001 01111", "H": "10001 10001 10001 11111 10001 10001 10001",
    "I": "11111 00100 00100 00100 00100 00100 11111", "J": "00111 00010 00010 00010 00010 10010 01100",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "M": "10001 11011 10101 10101 10001 10001 10001", "N": "10001 11001 10101 10011 10001 10001 10001",
    "O": "01110 10001 10001 10001 10001 10001 01110", "P": "11110 10001 10001 11110 10000 10000 10000",
    "Q": "01110 10001 10001 10001 10101 10010 01101", "R": "11110 10001 10001 11110 10100 10010 10001",
    "S": "01111 10000 10000 01110 00001 00001 11110", "T": "11111 00100 00100 00100 00100 00100 00100",
    "U": "10001 10001 10001 10001 10001 10001 01110", "V": "10001 10001 10001 10001 10001 01010 00100",
    "W": "10001 10001 10001 10101 10101 11011 10001", "X": "10001 10001 01010 00100 01010 10001 10001",
    "Y": "10001 10001 01010 00100 00100 00100 00100", "Z": "11111 00001 00010 00100 01000 10000 11111",
    " ": "00000 00000 00000 00000 00000 00000 00000",
}

# Every card loops on one clock: appear, hold for most of the loop, fade, repeat.
CSS = """
text{font-family:ui-monospace,'Cascadia Mono',Consolas,Menlo,'DejaVu Sans Mono',monospace}
.in{animation:in 14s both infinite}
.grow{animation:grow 14s both infinite;transform-box:fill-box;transform-origin:50% 100%}
.noise{opacity:0;animation:noise 14s both infinite}
.pulse{animation:pulse 2.8s ease-in-out infinite}
@keyframes in{0%{opacity:0}5%,94%{opacity:1}100%{opacity:0}}
@keyframes grow{0%{transform:scaleY(0)}8%,95%{transform:scaleY(1)}100%{transform:scaleY(0)}}
@keyframes noise{0%{opacity:.9}2%{opacity:.2}4%{opacity:1}6%{opacity:.3}8%{opacity:.9}10%,98%{opacity:0}100%{opacity:.9}}
@keyframes pulse{50%{opacity:.35}}
@media (prefers-reduced-motion:reduce){*{animation:none!important}}
"""


def get(url):
    headers = {"User-Agent": "profile-cards"}
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith("https://api.github.com/"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read().decode("utf-8")


def api(path):
    return json.loads(get("https://api.github.com/" + path))


def fetch():
    user = api(f"users/{USER}")
    repos = [r for r in api(f"users/{USER}/repos?per_page=100") if not r["fork"]]
    langs = {}
    for r in repos:
        for name, size in api(f"repos/{USER}/{r['name']}/languages").items():
            # Flutter generates the native runner code, so it is not counted.
            # This repo's own card generator is not counted either.
            if name not in CFG["ignore_languages"] and r["name"] != USER:
                langs[name] = langs.get(name, 0) + size
    page = get(f"https://github.com/users/{USER}/contributions")
    tips = {}
    for cell, tip in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)', page):
        n = re.match(r"\s*([\d,]+) contribution", tip)
        tips[cell] = int(n[1].replace(",", "")) if n else 0
    days = []
    for td in re.findall(r"<td[^>]*data-date[^>]*>", page):
        at = dict(re.findall(r'([\w-]+)="([^"]*)"', td))
        days.append((dt.date.fromisoformat(at["data-date"]), int(at["data-level"]), tips[at["id"]]))
    if not days:
        raise SystemExit("contribution calendar not found; keeping the old cards")
    days.sort()
    heads = {p["repo"]: api(f"repos/{USER}/{p['repo']}/commits?per_page=1")[0]["sha"][:7] for p in CFG["projects"]}
    return dict(
        user=user, repos={r["name"]: r for r in repos}, langs=langs, days=days, heads=heads,
        commits=api(f"search/commits?q=author:{USER}&per_page=1")["total_count"],
    )


def text(x, y, s, size, fill, weight=400, anchor="start", extra=""):
    # textLength keeps the layout identical whichever monospace font is installed.
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{fill}" font-weight="{weight}" text-anchor="{anchor}" '
            f'textLength="{len(s) * size * .6:.1f}" lengthAdjust="spacingAndGlyphs" xml:space="preserve" {extra}>{html.escape(s)}</text>')


def rect(x, y, w, h, fill, r=2, extra=""):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" rx="{r}" fill="{fill}" {extra}/>'


def late(s):
    return f'style="animation-delay:{s:.2f}s"'


def card(t, w, h, label, body):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" '
            f'aria-label="{html.escape(label)}"><title>{html.escape(label)}</title><style>{CSS}</style>'
            f'<rect x=".5" y=".5" width="{w - 1}" height="{h - 1}" rx="10" fill="{t["bg"]}" stroke="{t["line"]}"/>'
            f'{"".join(body)}</svg>\n')


def prompt(t, cmd, x=24, y=34):
    return text(x, y, "$", 15, t["accent"], 700) + text(x + 18, y, cmd, 15, t["text"], 700)


def mix(ramp, v):
    pos = max(0, min(1, v)) * (len(ramp) - 1)
    i = min(len(ramp) - 2, int(pos))
    a, b = (([int(c[k:k + 2], 16) for k in (1, 3, 5)]) for c in (ramp[i], ramp[i + 1]))
    return "#" + "".join(f"{round(p + (q - p) * (pos - i)):02x}" for p, q in zip(a, b))


def tanggal(d):
    return f"{d.day} {BULAN[d.month - 1]} {d.year}"


def header(t, d, dark):
    n, c, x0, y0 = len(PORTRAIT), 4.2, 20, 20
    body, step = [rect(x0, y0, n * c, n * c, t["tile"], 6)], 5
    for band in range(0, n, step):
        paths = {}
        for y in range(band, min(n, band + step)):
            for x, q in enumerate(PORTRAIT[y]):
                if q < 0:
                    continue
                # Light squares glow on dark; on light the same tones are drawn as ink.
                v = q / 9 if dark else 1 - q / 9 * .92
                s = c * (.42 + .5 * v)
                px, py = x0 + x * c + (c - s) / 2, y0 + y * c + (c - s) / 2
                paths.setdefault(mix(t["ramp"], v), []).append(f"M{px:.1f} {py:.1f}h{s:.1f}v{s:.1f}h-{s:.1f}z")
        body.append(f'<g class="in" {late((n - band) / n * 1.4)}>' +
                    "".join(f'<path fill="{k}" d="{"".join(v)}"/>' for k, v in paths.items()) + "</g>")
    name, rnd = CFG["name"].upper(), random.Random(7)
    cols = len(name) * 6 - 1
    c = min(21, 520 / cols)
    left = 296 + (520 - cols * c) / 2
    for y in range(7):
        for x in range(cols):
            on = x % 6 < 5 and FONT[name[x // 6]].split()[y][x % 6] == "1"
            px, py = left + x * c, 28 + y * c
            body.append(rect(px, py, c - 3, c - 3, t["tile"], 2))
            if on:
                body.append(rect(px, py, c - 3, c - 3, t["accent"], 2, f'class="in" {late(.9 + x * .04)}'))
            body.append(rect(px, py, c - 3, c - 3, rnd.choice(t["ramp"][1:4]), 2, f'class="noise" {late(x * .04 - rnd.random() * .3)}'))
    body += [text(556, 212, CFG["role"], 19, t["text"], 700, "middle"),
             text(556, 236, CFG["about"], 14, t["dim"], 400, "middle"),
             text(556, 260, CFG["location"], 13, t["accent"], 400, "middle")]
    return card(t, W, 292, f"{CFG['name']}, {CFG['role']}, {CFG['location']}", body)


def gitlog(t, d, dark):
    rows = sorted(((dt.date.fromisoformat(d["repos"][p["repo"]]["created_at"][:10]), d["heads"][p["repo"]], p["log"])
                   for p in CFG["projects"]), reverse=True)
    rows.append((dt.date.fromisoformat(d["user"]["created_at"][:10]), "0000000", "init: gabung GitHub"))
    body = [prompt(t, "git log --graph"), f'<path d="M31 66V{66 + 30 * (len(rows) - 1)}" stroke="{t["ramp"][2]}" stroke-width="2"/>']
    for i, (day, sha, msg) in enumerate(rows):
        y = 66 + i * 30
        body.append(rect(26, y - 5, 10, 10, t["accent"], 2, 'class="pulse"' if i == 0 else ""))
        line = text(52, y + 5, sha, 13.5, t["accent"])
        x = 120
        if i == 0:
            line += text(x, y + 5, "(HEAD -> main)", 13.5, t["accent"], 700)
            x += 122
        line += text(x, y + 5, msg, 13.5, t["text"]) + text(W - 24, y + 5, tanggal(day), 12, t["dim"], 400, "end")
        body.append(f'<g class="in" {late((len(rows) - i) * .22)}>{line}</g>')
    return card(t, W, 60 + 30 * len(rows), "Riwayat project: " + "; ".join(r[2] for r in rows), body)


def stack(t, d, dark):
    body, tw = [prompt(t, "ls stack/")], 126
    for i, (slug, label) in enumerate(CFG["stack"]):
        x, y = 24 + (i % 6) * (tw + 7.2), 52 + (i // 6) * 92
        body.append(f'<g class="in" {late(i * .1)}>' + rect(x, y, tw, 84, t["tile"], 8) +
                    f'<path transform="translate({x + tw / 2 - 15:.1f} {y + 14:.1f}) scale(1.25)" fill="{t["text"]}" d="{ICONS[slug]}"/>' +
                    text(round(x + tw / 2, 1), y + 68, label, 12, t["dim"], 400, "middle") + "</g>")
    rows = -(-len(CFG["stack"]) // 6)
    return card(t, W, 60 + rows * 92, "Tech stack: " + ", ".join(s[1] for s in CFG["stack"]), body)


def stats(t, d, dark):
    values = [("commit", d["commits"]), ("repo", d["user"]["public_repos"]), ("bahasa", len(d["langs"])),
              ("followers", d["user"]["followers"]), ("star", sum(r["stargazers_count"] for r in d["repos"].values()))]
    top = max(v for _, v in values) or 1
    body = [prompt(t, "git stats")]
    for i, (label, v) in enumerate(values):
        x, n = 30 + i * 78, round((v / top) ** .5 * 10) if v else 0
        bar = "".join(rect(x + k * 13, 188 - j * 13, 11, 11, mix(t["ramp"], .3 + .07 * j), 2) for j in range(n) for k in range(4))
        body.append(f'<g class="grow" {late(i * .15)}>{bar}</g>')
        body += [text(x + 25, 192 - n * 13, f"{v}", 14, t["text"], 700, "middle"), text(x + 25, 220, label, 12, t["dim"], 400, "middle")]
    body.append(f'<path d="M424 20V222" stroke="{t["line"]}"/>')
    body.append(prompt(t, "cloc --languages", 448))
    total = sum(d["langs"].values()) or 1
    ranked = sorted(d["langs"].items(), key=lambda kv: -kv[1])
    shares = ranked[:5] + ([("Lainnya", sum(v for _, v in ranked[5:]))] if len(ranked) > 5 else [])
    exact = [v / total * 100 for _, v in shares]
    cells = [int(e) for e in exact]
    for i in sorted(range(len(exact)), key=lambda i: cells[i] - exact[i])[:100 - sum(cells)]:
        cells[i] += 1
    # Dominant language gets the mid tone, the rest step apart from it.
    tones = [t["ramp"][2], t["ramp"][3], t["ramp"][4], t["ramp"][1], t["dim"], t["line"]]
    order = [i for i, c in enumerate(cells) for _ in range(c)]
    for k, i in enumerate(order):
        body.append(rect(448 + k % 10 * 16.5, 54 + k // 10 * 16.5, 14, 14, tones[i], 2, f'class="in" {late(k // 10 * .12)}'))
    for i, (name, _) in enumerate(shares):
        y = 68 + i * 26
        body += [rect(636, y - 10, 11, 11, tones[i], 2), text(656, y, name, 13, t["text"]),
                 text(W - 24, y, f"{exact[i]:.0f}%" if exact[i] >= 1 else "<1%", 13, t["dim"], 400, "end")]
    return card(t, W, 242, "Statistik: " + ", ".join(f"{v} {k}" for k, v in values) + ". Bahasa: " +
                ", ".join(f"{n} {e:.0f}%" for (n, _), e in zip(shares, exact)), body)


def calendar(t, d, dark):
    days, c = d["days"], 11.2
    first = days[0][0]
    body, seen = [prompt(t, 'git log --since="1 year ago"')], None
    weeks = {}
    for day, level, n in days:
        wk, wd = (day - first).days // 7, (day - first).days % 7
        x, y = 24 + wk * c, 72 + wd * c
        weeks.setdefault(wk, []).append(rect(x, y, c - 2, c - 2, t["tile"] if not level else t["ramp"][level], 2))
        if wd == 0 and day.month != seen:
            if day.day <= 7:
                body.append(text(round(x, 1), 62, BULAN[day.month - 1], 10.5, t["dim"]))
            seen = day.month
    for wk, cells in weeks.items():
        body.append(f'<g class="in" {late(wk * .03)}>{"".join(cells)}</g>')
    body.append(text(24, 172, "sepi", 11, t["dim"]))
    body += [rect(58 + i * c, 163, c - 2, c - 2, ([t["tile"]] + t["ramp"][1:])[i], 2) for i in range(5)]
    body.append(text(120, 172, "ramai", 11, t["dim"]))
    busy = max(days, key=lambda r: r[2])
    rows = [("total kontribusi", f"{sum(n for *_, n in days)}", "setahun terakhir"),
            ("hari aktif", f"{sum(n > 0 for *_, n in days)} hari", "setahun terakhir"),
            ("hari tersibuk", f"{busy[2]} kontribusi", tanggal(busy[0]))]
    for i, (a, b, e) in enumerate(rows):
        y = 34 + i * 52
        body += [text(642, y, a, 11, t["dim"]), text(642, y + 19, b, 17, t["accent"], 700), text(642, y + 32, e, 10, t["dim"])]
    return card(t, W, 190, "Kontribusi: " + ", ".join(f"{a} {b}" for a, b, _ in rows), body)


def heading(t, d, dark):
    body = [prompt(t, "ls projects/")]
    body += [rect(W - 24 - (18 - i) * 13, 23, 10, 10, t["ramp"][1 + i % 3], 2, f'class="pulse" {late(i * .15)}') for i in range(18)]
    return card(t, W, 56, "Project", body)


def project(p):
    def draw(t, d, dark):
        w, body = 412, []
        body += [rect(22, 24, 11, 11, t["accent"], 2, 'class="pulse"'), text(42, 35, p["title"], 16, t["text"], 700)]
        body += [text(22, 64 + i * 19, line, 13, t["dim"]) for i, line in enumerate(p["text"])]
        x = 22
        for i, tag in enumerate(p["tags"]):
            tw = len(tag) * 7.2 + 16
            body.append(f'<g class="in" {late(.4 + i * .2)}>' + rect(x, 102, tw, 22, t["tile"], 5) + text(x + 8, 117, tag, 12, t["accent"]) + "</g>")
            x += tw + 8
        body += [rect(22, 142, 10, 10, t["ramp"][3], 2), text(40, 151, p["language"], 12, t["text"])]
        return card(t, w, 170, f"{p['title']}: {' '.join(p['text'])}", body)
    return draw


def push(t, d, dark):
    n, c = 61, 13
    body = [prompt(t, "git push origin main")]
    for i in range(n):
        body.append(rect(24 + i * c, 50, c - 2.5, 18, t["tile"], 2))
        body.append(rect(24 + i * c, 50, c - 2.5, 18, mix(t["ramp"], .3 + .6 * i / n), 2, f'class="in" {late(i * .04)}'))
    body.append(text(24, 92, "Everything up-to-date", 13, t["dim"], 400, "start", f'class="in" {late(2.6)}'))
    return card(t, W, 110, "git push origin main: Everything up-to-date", body)


def main():
    data = fetch()
    cards = dict(header=header, log=gitlog, stack=stack, stats=stats, calendar=calendar, projects=heading, push=push)
    cards.update({f"project-{i + 1}": project(p) for i, p in enumerate(CFG["projects"])})
    done = {f"{name}-{th}.svg": draw(t, data, th == "dark") for name, draw in cards.items() for th, t in THEMES.items()}
    OUT.mkdir(exist_ok=True)
    for name, svg in done.items():
        (OUT / name).write_text(svg, encoding="utf-8", newline="\n")
    print(f"{len(done)} cards, {sum(map(len, done.values())) // 1024} KB")


if __name__ == "__main__":
    main()
