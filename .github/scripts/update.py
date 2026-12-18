#!/usr/bin/env python3
"""Regenerates the data-driven parts of assets/metrics.svg and assets/game.svg
from live GitHub data. Uses only the standard library."""
import json, math, os, re, sys, urllib.request
from collections import Counter
from datetime import datetime, timezone, timedelta

USER = os.environ.get("GH_USER", "ThirstyFishX")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
TZ = timezone(timedelta(hours=3))
A = "assets/"
F = lambda v: f"{v:.1f}"


def get(url, accept="application/vnd.github+json"):
    h = {"User-Agent": "profile-updater", "Accept": accept}
    if TOKEN and "api.github.com" in url:
        h["Authorization"] = "Bearer " + TOKEN
    with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=60) as r:
        return r.read().decode()


# ---------------------------------------------------------------- data
def contributions():
    if os.environ.get("DAYS_JSON"):
        return json.load(open(os.environ["DAYS_JSON"]))
    html = get(f"https://github.com/users/{USER}/contributions", "text/html")
    cells, tips = [], {}
    for m in re.finditer(r"<td[^>]*>", html):
        t = m.group(0)
        d, l, i = (re.search(p, t) for p in (r'data-date="([^"]+)"', r'data-level="(\d)"', r'id="([^"]+)"'))
        if d and l and i:
            cells.append((d.group(1), int(l.group(1)), i.group(1)))
    for m in re.finditer(r'<tool-tip[^>]*for="([^"]+)"[^>]*>([^<]*)</tool-tip>', html):
        n = re.match(r"(\d[\d,]*)\s+contribution", m.group(2).strip())
        tips[m.group(1)] = int(n.group(1).replace(",", "")) if n else 0
    cells.sort()
    days = [[d, l, tips.get(i, 0)] for d, l, i in cells]
    if not days:
        sys.exit("no contribution data")
    first = datetime.strptime(days[0][0], "%Y-%m-%d")
    pad = (first.weekday() + 1) % 7  # weeks start on Sunday
    for k in range(pad, 0, -1):
        d = (first - timedelta(days=k)).strftime("%Y-%m-%d")
        days.insert(0, [d, 0, 0])
    return days


def streak(days):
    best = cur = 0
    for _, l, n in days:
        cur = cur + 1 if (l > 0 or n > 0) else 0
        best = max(best, cur)
    return best


def commit_hours():
    hrs = [0] * 24
    try:
        repos = json.loads(get(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner"))
        for r in repos:
            if r.get("fork"):
                continue
            try:
                cs = json.loads(get(f"https://api.github.com/repos/{r['full_name']}/commits?author={USER}&per_page=100"))
            except Exception:
                continue
            for c in cs:
                dt = datetime.strptime(c["commit"]["author"]["date"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                hrs[dt.astimezone(TZ).hour] += 1
    except Exception as e:
        print("hours skipped:", e)
    return hrs


# ---------------------------------------------------------------- metrics.svg
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"


def txt(x, y, s, size=8, fill="#8b949e"):
    return f'<text x="{x}" y="{y}" text-anchor="middle" font-family="{FONT}" font-size="{size}" fill="{fill}">{s}</text>'


def hour_bars(hrs):
    mx = max(hrs) or 1
    out = ""
    for h in range(24):
        x = 276 + 13.5 * h
        cx = x + 4.5
        if hrs[h] == 0:
            out += f'<rect x="{x:g}" y="282" width="9" height="2" rx="1" fill="#21262d"/>'
        else:
            ht = hrs[h] / mx * 70
            y = 284 - ht
            b = f"{0.3 + h * 0.03:g}s"
            out += (f'<rect x="{x:g}" y="{F(y)}" width="9" height="{F(ht)}" rx="1.5" fill="#3fb950">'
                    f'<animate attributeName="height" values="0;{F(ht)}" dur=".7s" begin="{b}" fill="freeze"/>'
                    f'<animate attributeName="y" values="284;{F(y)}" dur=".7s" begin="{b}" fill="freeze"/></rect>')
            out += txt(f"{cx:g}", F(y - 4), hrs[h])
        if h % 3 == 0:
            out += txt(f"{cx:g}", 298, f"{h:02d}")
    return out


def week_bars(days):
    sums = [0] * 7
    for idx, (_, l, _) in enumerate(days):
        sums[idx % 7] += l
    mx = max(sums) or 1
    names = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
    out = ""
    for i, v in enumerate(sums):
        x = 278 + 20 * i
        ht = max(v / mx * 62, 2)
        y = 414 - ht
        b = f"{i * 0.05:g}s"
        out += (f'<rect x="{x}.0" y="{F(y)}" width="13" height="{F(ht)}" rx="1.5" fill="#3fb950">'
                f'<animate attributeName="height" values="0;{F(ht)}" dur=".7s" begin="{b}" fill="freeze"/>'
                f'<animate attributeName="y" values="414;{F(y)}" dur=".7s" begin="{b}" fill="freeze"/></rect>')
        out += txt(f"{x + 6.5:g}", 428, names[i])
    return out


def stage(n):
    return 0 if n <= 0 else 1 if n < 5 else 2 if n < 25 else 3 if n < 75 else 4 if n < 150 else 5


def tri(x, by, w, h, l, r):
    return (f'<path d="M{F(x)},{F(by - h)}L{F(x - w / 2)},{F(by)}L{F(x)},{F(by + 1.2)}Z" fill="{l}"/>'
            f'<path d="M{F(x)},{F(by - h)}L{F(x + w / 2)},{F(by)}L{F(x)},{F(by + 1.2)}Z" fill="{r}"/>')


def trunk(x, by, w, h):
    return f'<rect x="{F(x - w / 2)}" y="{F(by - h)}" width="{w}" height="{h}" fill="#7a4a22"/>'


def tree(s, x, y, seed):
    g = ""
    if s == 1:
        g = (f'<path d="M{F(x)},{F(y)}L{F(x + .6)},{F(y - 5.5)}M{F(x + .5)},{F(y - 3.4)}L{F(x + 3)},{F(y - 5.6)}'
             f'M{F(x + .5)},{F(y - 4.4)}L{F(x - 2.2)},{F(y - 6.6)}" stroke="#9a6a3a" stroke-width="1.1" stroke-linecap="round" fill="none"/>'
             f'<circle cx="{F(x + 3)}" cy="{F(y - 5.8)}" r="1.2" fill="#6ee7a0"/><circle cx="{F(x - 2.2)}" cy="{F(y - 6.8)}" r="1.2" fill="#4ade80"/>')
    elif s == 2:
        g = trunk(x, y, 1.4, 6) + tri(x, y - 3, 8, 10, "#2f9e57", "#5be08f")
    elif s == 3:
        g = trunk(x, y, 2, 5) + tri(x, y - 2, 14, 16, "#1f8a4c", "#34d17a")
    elif s == 4:
        g = trunk(x, y, 3.2, 8) + tri(x, y - 3, 21, 17, "#17753c", "#2cbc62") + tri(x, y - 12, 16, 14, "#1c8f47", "#3fd776")
    elif s == 5:
        g = (f'<ellipse cx="{F(x)}" cy="{F(y - 22)}" rx="22" ry="26" fill="#3fb950" opacity=".14"/>' + trunk(x, y, 4.4, 11)
             + tri(x, y - 4, 31, 20, "#126a34", "#25a957") + tri(x, y - 17, 25, 18, "#177a3e", "#2fc468")
             + tri(x, y - 29, 18, 16, "#1e9a4b", "#4fe083") + f'<circle cx="{F(x)}" cy="{F(y - 46)}" r="1.8" fill="#fde68a"/>')
    if s >= 3:
        a = f"{1 + seed % 3 * .4:.1f}"
        rot = lambda v: f"{v} {F(x)} {F(y)}"
        g = (f'<g>{g}<animateTransform attributeName="transform" type="rotate" values="{rot(0)};{rot(a)};{rot(0)};{rot("-" + a)};{rot(0)}" '
             f'dur="{4 + seed % 4}s" repeatCount="indefinite"/></g>')
    return g


def forest(days):
    days = days[-182:]
    c, ox, oy = 10, 705, 100
    diag = {}
    for idx, (_, _, n) in enumerate(days):
        i, j = idx // 7, idx % 7
        diag.setdefault(i + j, []).append((i, j, n))
    out = ""
    for k in sorted(diag):
        g = ""
        for i, j, n in diag[k]:
            X, Y, s = ox + (i - j) * c, oy + (i + j) * c * .5, stage(n)
            t = "#12301f" if (i + j) % 2 else "#143523"
            g += (f'<path d="M{F(X)},{F(Y - 3)}L{F(X + c)},{F(Y - 3 + c / 2)}L{F(X)},{F(Y - 3 + c)}L{F(X - c)},{F(Y - 3 + c / 2)}Z" fill="{"#173c28" if s else t}"/>'
                  f'<path d="M{F(X - c)},{F(Y - 3 + c / 2)}L{F(X)},{F(Y - 3 + c)}L{F(X)},{F(Y + c)}L{F(X - c)},{F(Y + c / 2)}Z" fill="#0b1a12"/>'
                  f'<path d="M{F(X + c)},{F(Y - 3 + c / 2)}L{F(X)},{F(Y - 3 + c)}L{F(X)},{F(Y + c)}L{F(X + c)},{F(Y + c / 2)}Z" fill="#08140d"/>')
            if s:
                g += tree(s, X, Y - 3 + c / 2 + 1, i * 7 + j)
        b = f"{k * .05:.2f}s"
        out += (f'<g opacity="0"><animate attributeName="opacity" values="0;1" dur=".5s" begin="{b}" fill="freeze"/>'
                f'<animateTransform attributeName="transform" type="translate" values="0 6;0 0" dur=".5s" begin="{b}" fill="freeze"/>{g}</g>')
    return out, sum(1 for d in days if d[2] > 0)


def between(s, a, b, new, start=0):
    i = s.index(a, start) + len(a)
    j = s.index(b, i)
    return s[:i] + new + s[j:]


def build_metrics(days, hrs):
    p = A + "metrics.svg"
    s = open(p, encoding="utf-8").read()
    f, trees = forest(days)
    s = between(s, "Contribution forest</text>", '<g transform="translate(628,278)"', f)
    s = re.sub(r"Longest streak \d+ days?", f"Longest streak {streak(days)} days", s)
    s = re.sub(r"\d+ trees grown this half year", f"{trees} trees grown this half year", s)
    if sum(hrs):
        s = between(s, "Commit activity per time of day</text>", '<text x="348" y="352"', hour_bars(hrs))
    s = between(s, "Contribution activity per day</text>", '<text x="', week_bars(days), s.index("Contribution activity per day</text>"))
    open(p, "w", encoding="utf-8").write(s)


# ---------------------------------------------------------------- game.svg
GREEN = {1: "#0e4429", 2: "#006d32", 3: "#26a641", 4: "#39d353"}
EMPTY = "#161b22"
DUR = 45


def path_samples(d):
    toks = re.findall(r"[MLQ]|-?\d+\.?\d*", d)
    pts, i, cur = [], 0, None
    while i < len(toks):
        c = toks[i]; i += 1
        if c in "ML":
            x, y = float(toks[i]), float(toks[i + 1]); i += 2
            if c == "M" or cur is None:
                pts.append((x, y))
            else:
                n = max(int(math.hypot(x - cur[0], y - cur[1])), 1)
                pts += [(cur[0] + (x - cur[0]) * k / n, cur[1] + (y - cur[1]) * k / n) for k in range(1, n + 1)]
            cur = (x, y)
        elif c == "Q":
            qx, qy, x, y = (float(t) for t in toks[i:i + 4]); i += 4
            for k in range(1, 17):
                t = k / 16
                pts.append(((1 - t) ** 2 * cur[0] + 2 * (1 - t) * t * qx + t * t * x,
                            (1 - t) ** 2 * cur[1] + 2 * (1 - t) * t * qy + t * t * y))
            cur = (x, y)
    # resample at 1px arc-length steps
    out, acc, j = [pts[0]], 0.0, 0
    cum = [0.0]
    for a, b in zip(pts, pts[1:]):
        cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    for step in range(1, int(cum[-1])):
        while cum[j + 1] < step:
            j += 1
        seg = cum[j + 1] - cum[j] or 1
        f = (step - cum[j]) / seg
        out.append((pts[j][0] + (pts[j + 1][0] - pts[j][0]) * f, pts[j][1] + (pts[j + 1][1] - pts[j][1]) * f))
    return out


def build_game(days):
    p = A + "game.svg"
    s = open(p, encoding="utf-8").read()
    pre_end = s.index('<text x="972" y="34"')
    board_end = s.index('rx="8" fill="#010409" stroke="#21262d"/>') + len('rx="8" fill="#010409" stroke="#21262d"/>')
    tiles_end = s.index("<g", board_end)
    d = re.search(r'<animateMotion[^>]*path="([^"]+)"', s).group(1)
    kp = re.search(r'keyPoints="([\d.]+);([\d.]+)"', s)
    pts = path_samples(d)
    total = len(pts)
    L = round((float(kp.group(2)) - float(kp.group(1))) * total)
    s0 = round(float(kp.group(1)) * total)
    cells = {}
    for k in range(L):
        x, y = pts[(s0 + k) % total]
        cells.setdefault((int(x // 8), int(y // 8)), []).append((k, x, y))

    def reach(cx, cy):
        best = None
        for gx in range(int(cx // 8) - 1, int(cx // 8) + 2):
            for gy in range(int(cy // 8) - 1, int(cy // 8) + 2):
                for k, x, y in cells.get((gx, gy), ()):
                    if math.hypot(x - cx, y - cy) <= 5 and (best is None or k < best):
                        best = k
        return best

    grid = days[-371:] if len(days) >= 371 else days
    cols = (len(grid) + 6) // 7
    cols = min(cols, 53)
    grid = grid[-cols * 7:]
    tiles, times = "", []
    for idx, (_, lvl, n) in enumerate(grid):
        i, j = idx // 7, idx % 7
        cx, cy = 84 + 16 * i, 108 + 16 * j
        rect = f'<rect x="{cx - 6}" y="{cy - 6}" width="12" height="12" rx="2.5" fill='
        if lvl > 0 or n > 0:
            lvl = max(lvl, 1)
            k = reach(cx, cy)
            if k is None:
                tiles += rect + f'"{GREEN[lvl]}"/>'
                continue
            t = k / L
            times.append(t)
            tiles += (rect + f'"{GREEN[lvl]}"><animate attributeName="fill" calcMode="discrete" values="{GREEN[lvl]};{EMPTY};{EMPTY}" '
                      f'keyTimes="0;{t:.4f};1" dur="{DUR}s" repeatCount="indefinite"/></rect>')
        else:
            tiles += rect + f'"{EMPTY}"/>'
    times.sort()
    N = len(times)
    tail = '<tspan fill="#8b949e" font-weight="400" font-size="12">  contributions eaten</tspan></text>'
    head = f'<text x="972" y="34" text-anchor="end" font-family="{FONT}" font-size="14" font-weight="600" fill="#c9d1d9" opacity="0">'
    counters = ""
    for k in range(N + 1):
        if k == 0:
            v, kt = "1;0;0", f"0;{times[0]:.4f};1" if N else "0;1;1"
        elif k == N:
            v, kt = "0;1;1", f"0;{times[-1]:.4f};1"
        else:
            v, kt = "0;1;0;0", f"0;{times[k - 1]:.4f};{times[k]:.4f};1"
        counters += (head + f'<animate attributeName="opacity" calcMode="discrete" values="{v}" keyTimes="{kt}" dur="{DUR}s" repeatCount="indefinite"/>'
                     f'{k} / {N}' + tail)
    base = s[:pre_end]
    board = s[s.index('<rect x="16" y="52"'):board_end]
    open(p, "w", encoding="utf-8").write(base + counters + board + tiles + s[tiles_end:])
    print("game tiles eaten:", N)


if __name__ == "__main__":
    days = contributions()
    hrs = commit_hours()
    build_metrics(days, hrs)
    build_game(days)
    print("ok", len(days), "days, longest streak", streak(days))
