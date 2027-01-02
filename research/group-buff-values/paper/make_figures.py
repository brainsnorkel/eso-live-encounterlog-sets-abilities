"""The paper's figures as SVG files (paper/figures/*.svg), drawn from the
survey's outputs in ../out. No plotting library: the marks are written out.

Each file stands alone (white surface, light inks as fallbacks) and can be put
inline in a page whose stylesheet sets the --viz-* variables for its theme.

Run: python -X utf8 make_figures.py
"""
import os
import re
import sys
from xml.sax.saxutils import escape

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "out")
FIG = os.path.join(HERE, "figures")
sys.path.insert(0, ROOT)
from watch import SRC_PLACEBO, TGT_PLACEBO  # noqa: E402

PLACEBOS = set(SRC_PLACEBO) | set(TGT_PLACEBO)
FONT = "system-ui, -apple-system, 'Segoe UI', sans-serif"
# class -> (property, variable, light fallback)
STYLE = {
    "bg": ("fill", "--viz-surface", "#ffffff"),
    "ink": ("fill", "--viz-ink", "#191919"),
    "ink2": ("fill", "--viz-ink2", "#666666"),
    "grid": ("stroke", "--viz-grid", "#e7e7e7"),
    "axis": ("stroke", "--viz-axis", "#c2c2c2"),
    "whisk": ("stroke", "--viz-ink", "#191919"),
    "s1": ("fill", "--viz-s1", "#257de0"),
    "s1s": ("stroke", "--viz-s1", "#257de0"),
    "s1l": ("fill", "--viz-s1-light", "#84b9f3"),
    "s1ls": ("stroke", "--viz-s1-light", "#84b9f3"),
    "s2s": ("stroke", "--viz-s2", "#f47230"),
    "ctx": ("fill", "--viz-context", "#9c9c9c"),
    "ctxs": ("stroke", "--viz-context", "#9c9c9c"),
    "ring": ("stroke", "--viz-surface", "#ffffff"),
    "hole": ("fill", "--viz-surface", "#ffffff"),
}
CSS = "".join(f".{c}{{{prop}:var({var},{val})}}" for c, (prop, var, val) in STYLE.items())
CSS += f"text{{font-family:{FONT}}}.num{{font-variant-numeric:tabular-nums}}"

HEADLINE = [  # the rows of the value figures, with the pool each belongs to
    ("(the group's critical damage effects together)", "The group's critical damage effects, together", "critical damage"),
    ("Major Breach", "Major Breach", "armour"),
    ("Major Brutality or Sorcery", "Major Brutality or Sorcery", "weapon/spell damage"),
    ("Minor Breach", "Minor Breach", "armour"),
    ("Major Vulnerability", "Major Vulnerability", "damage taken"),
    ("Minor Vulnerability", "Minor Vulnerability", "damage taken"),
    ("Minor Brutality or Sorcery", "Minor Brutality or Sorcery", "weapon/spell damage"),
    ("Major Courage", "Major Courage", "weapon/spell damage"),
    ("Minor Savagery or Prophecy", "Minor Savagery or Prophecy", "critical chance"),
    ("Major Slayer", "Major Slayer", "damage done"),
    ("Minor Berserk", "Minor Berserk", "damage done"),
    ("Major Force", "Major Force", "critical damage"),
    ("Lucent Echoes", "Lucent Echoes", "critical damage"),
    ("Crusher", "Crusher", "armour"),
    ("Major Berserk", "Major Berserk", "damage done"),
    ("Minor Courage", "Minor Courage", "weapon/spell damage"),
    ("Minor Brittle", "Minor Brittle", "critical damage"),
    ("Pearlescent Ward", "Pearlescent Ward", "weapon/spell damage"),
    ("Powerful Assault", "Powerful Assault", "weapon/spell damage"),
    ("Aura of Pride", "Aura of Pride", "weapon/spell damage"),
    ("Resonating Glyphic", "Resonating Glyphic", "weapon/spell damage"),
    ("Roar of Alkosh", "Roar of Alkosh", "armour"),
    ("Aggressive Horn (the larger pools)", "War horn's larger pools", "maximum resources"),
    ("Bright Harbinger", "Bright Harbinger", "not established"),
    ("Calculated Defense", "Calculated Defense", "not established"),
    ("Exploitation", "Exploitation", "armour"),
    ("Touch of Z'en", "Touch of Z'en", "damage taken"),
    ("Standard of Might", "Standard of Might", "not established"),
    ("Shattering Banner", "Shattering Banner", "not established"),
    ("Bloody Knife", "Bloody Knife", "not established"),
    ("Chilling Knife", "Chilling Knife", "not established"),
    ("Shattering Knife", "Shattering Knife", "not established"),
    ("Venomous Knife", "Venomous Knife", "not established"),
    ("Heat Shock", "Heat Shock", "not established"),
    ("Traumatic Burns", "Traumatic Burns", "not established"),
    ("Behemoth's Vulnerability", "Behemoth's Vulnerability", "not established"),
]
POOL_ROW = HEADLINE[0][0]


class Svg:
    def __init__(self, width, height, title, desc):
        self.w, self.h = width, height
        self.parts = [f"<title>{escape(title)}</title>", f"<desc>{escape(desc)}</desc>",
                      f'<rect class="bg" x="0" y="0" width="{width}" height="{height}"/>']

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, cls="ink", size=12, anchor="start", weight=None, italic=False, num=False):
        attrs = f'x="{x:.1f}" y="{y:.1f}" font-size="{size}" class="{cls}{" num" if num else ""}"'
        if anchor != "start":
            attrs += f' text-anchor="{anchor}"'
        if weight:
            attrs += f' font-weight="{weight}"'
        if italic:
            attrs += ' font-style="italic"'
        self.add(f"<text {attrs}>{escape(str(s))}</text>")

    def line(self, x1, y1, x2, y2, cls="grid", width=1, cap=None):
        extra = f' stroke-linecap="{cap}"' if cap else ""
        self.add(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" class="{cls}" stroke-width="{width}"{extra}/>')

    def rect(self, x, y, w, h, cls, rx=0, tip=None):
        t = f"<title>{escape(tip)}</title>" if tip else ""
        self.add(f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(w, 0):.1f}" height="{h:.1f}" rx="{rx}" class="{cls}">{t}</rect>')

    def bar(self, x0, x1, y, h, cls, tip=None, r=4):
        """A horizontal bar from the baseline x0 to x1: square at the baseline, rounded at the data end."""
        if x1 - x0 < 0.5:
            return
        r = min(r, h / 2, x1 - x0)
        t = f"<title>{escape(tip)}</title>" if tip else ""
        d = (f"M{x0:.1f} {y:.1f}H{x1 - r:.1f}A{r} {r} 0 0 1 {x1:.1f} {y + r:.1f}V{y + h - r:.1f}"
             f"A{r} {r} 0 0 1 {x1 - r:.1f} {y + h:.1f}H{x0:.1f}Z")
        self.add(f'<path d="{d}" class="{cls}">{t}</path>')

    def column(self, x, w, y0, y1, cls, tip=None, r=4):
        """A column from the baseline y0 up to y1: rounded at the top."""
        if y0 - y1 < 0.5:
            return
        r = min(r, w / 2, y0 - y1)
        t = f"<title>{escape(tip)}</title>" if tip else ""
        d = (f"M{x:.1f} {y0:.1f}V{y1 + r:.1f}A{r} {r} 0 0 1 {x + r:.1f} {y1:.1f}H{x + w - r:.1f}"
             f"A{r} {r} 0 0 1 {x + w:.1f} {y1 + r:.1f}V{y0:.1f}Z")
        self.add(f'<path d="{d}" class="{cls}">{t}</path>')

    def dot(self, cx, cy, cls="s1", r=4.5, tip=None, hollow=None):
        """A marker with a surface ring; hollow=<stroke class> draws an open ring instead."""
        t = f"<title>{escape(tip)}</title>" if tip else ""
        if hollow:
            self.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r + 1.5:.1f}" class="hole"/>')
            self.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r - 0.5:.1f}" class="hole {hollow}" stroke-width="2">{t}</circle>')
        else:
            self.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r}" class="{cls} ring" stroke-width="2">{t}</circle>')

    def polyline(self, pts, cls, width=2):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polyline points="{p}" fill="none" class="{cls}" stroke-width="{width}" stroke-linejoin="round" stroke-linecap="round"/>')

    def polygon(self, pts, cls, opacity=0.1):
        p = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        self.add(f'<polygon points="{p}" class="{cls}" fill-opacity="{opacity}"/>')

    def render(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" '
                f'role="img"><style>{CSS}</style>' + "".join(self.parts) + "</svg>\n")


def save(name, svg):
    os.makedirs(FIG, exist_ok=True)
    with open(os.path.join(FIG, name + ".svg"), "w", encoding="utf-8") as fh:
        fh.write(svg.render())
    print(f"{name}.svg  {svg.w}x{svg.h}")


def signed(x, digits=1):
    """'+3.6%' or, with a real minus sign, '\u22120.1%'."""
    return f"{100 * x:+.{digits}f}%".replace("-", "\u2212")


def pc(x, digits=1):
    return f"{100 * x:.{digits}f}%"


# ---- figure 1: the pair method (an illustration) ----

def fig_pair_method():
    s = Svg(720, 300, "The pair method", "An illustration: seven hits of one skill by one player on one target. "
            "Major Courage arrives between the third and the fourth hit. Pairs of neighbouring hits in which nothing "
            "followed changed give the noise floor; the pair that spans the change gives the effect's factor.")
    left, right, top, base = 120, 700, 104, 216
    hits = [21410, 21432, 21395, 22590, 22574, 22611, 22583]
    lo, hi = 21000, 23000
    xs = [left + 44 + i * 82 for i in range(len(hits))]

    def y(v):
        return base - (v - lo) / (hi - lo) * (base - top)
    s.text(0, 16, "Illustration, not data", "ink2", 11, italic=True)
    # the buff's band
    s.text(0, 52, "Major Courage", "ink", 12)
    s.text(0, 67, "on the attacker", "ink2", 11)
    s.line(left, 55, right, 55, "axis")
    on_x = (xs[2] + xs[3]) / 2
    s.rect(on_x, 49, right - on_x, 12, "s1l", rx=3)
    s.text(on_x + 8, 43, "gained here", "ink2", 11)
    # the hits
    s.text(0, y(22000) - 3, "Damage of", "ink", 12)
    s.text(0, y(22000) + 12, "each hit", "ink", 12)
    s.text(left, top - 14, "seven hits of one skill by one player on one target", "ink2", 11)
    for v in (21000, 22000, 23000):
        s.line(left, y(v), right, y(v), "grid")
        s.text(left - 6, y(v) + 4, f"{v:,}", "ink2", 11, "end", num=True)
    for i, (x, v) in enumerate(zip(xs, hits)):
        s.dot(x, y(v), "s1", 5, tip=f"hit {i + 1}: {v:,}")
    s.text(xs[2], y(hits[2]) + 20, f"{hits[2]:,}", "ink", 11, "middle", num=True)
    s.text(xs[3], y(hits[3]) - 11, f"{hits[3]:,}", "ink", 11, "middle", num=True)
    # the pairs
    yb = base + 22
    for i in range(len(hits) - 1):
        a, b = xs[i] + 6, xs[i + 1] - 6
        flip = i == 2
        cls = "whisk" if flip else "ctxs"
        s.line(a, yb, b, yb, cls, 1.5 if flip else 1)
        s.line(a, yb - 4, a, yb, cls, 1.5 if flip else 1)
        s.line(b, yb - 4, b, yb, cls, 1.5 if flip else 1)
        s.text((a + b) / 2, yb + 15, f"×{hits[i + 1] / hits[i]:.3f}", "ink" if flip else "ink2", 11, "middle",
               weight="600" if flip else None, num=True)
    s.text(0, yb + 4, "Each hit against", "ink", 12)
    s.text(0, yb + 18, "the one before", "ink2", 11)
    s.text((xs[0] + xs[2]) / 2, yb + 34, "nothing followed changed:", "ink2", 11, "middle")
    s.text((xs[0] + xs[2]) / 2, yb + 48, "null pairs, the noise floor", "ink2", 11, "middle")
    s.text((xs[2] + xs[3]) / 2, yb + 34, "one effect changed:", "ink", 11, "middle", weight="600")
    s.text((xs[2] + xs[3]) / 2, yb + 48, "its factor on a hit", "ink", 11, "middle", weight="600")
    s.text((xs[4] + xs[6]) / 2, yb + 34, "nothing followed changed:", "ink2", 11, "middle")
    s.text((xs[4] + xs[6]) / 2, yb + 48, "null pairs again", "ink2", 11, "middle")
    s.text(right, 16, "time →  (the two hits of a pair are at most 4 s apart)", "ink2", 11, "end")
    save("fig1-pair-method", s)


# ---- figure 2: fight against fight, hit against hit ----

def naive_rows():
    rows, on = [], False
    with open(os.path.join(OUT, "checks.txt"), encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("== the naive comparison"):
                on = True
                continue
            if on and line.startswith("== "):
                break
            m = re.match(r"\s{2}(\S.*?)\s+(\d+)\s+([\d.]+)%\s+([\d.]+)%\s+([+-][\d.]+)%\s+([+-][\d.]+)%\s*$", line)
            if on and m:
                rows.append((m.group(1), float(m.group(5)) / 100))
    return rows


def fig_two_methods():
    rows = sorted(naive_rows(), key=lambda r: -r[1])
    e = pd.read_csv(os.path.join(OUT, "effects.csv"))
    e = e[(e.group == "large") & (e.hits == "critical")].set_index("effect")
    rh, top = 17, 86
    height = top + rh * len(rows) + 44
    s = Svg(720, height, "Two ways to ask what an effect is worth",
            "Left: within each trial boss, damage per second in the half of the fights with more of an effect against "
            "the half with less. Right: the same effects by the pair method. Placebos, which the damage formula does "
            "not read, rank among the real effects on the left and sit at zero on the right.")
    lab, a0, a1, b0, b1 = 150, 160, 410, 450, 700
    amin, amax, bmin, bmax = -0.03, 0.40, -0.02, 0.18  # one placebo reads -2%: an axis from 0 drew it on its own label

    def xa(v):
        return a0 + (v - amin) / (amax - amin) * (a1 - a0)

    def xb(v):
        return b0 + (v - bmin) / (bmax - bmin) * (b1 - b0)
    s.dot(6, 14, "s1", 4.5)
    s.text(16, 18, "an effect the damage formula reads", "ink", 11.5)
    s.dot(236, 14, hollow="s2s")
    s.text(246, 18, "a placebo: an effect the formula should not read", "ink", 11.5)
    s.text(a0, 44, "Fight against fight", "ink", 12.5, weight="600")
    s.text(a0, 59, "damage per second, fights of one boss with more", "ink2", 11)
    s.text(a0, 72, "of the effect against fights with less", "ink2", 11)
    s.text(b0, 44, "Hit against hit (the pair method)", "ink", 12.5, weight="600")
    s.text(b0, 59, "the later hit of a pair against the earlier one,", "ink2", 11)
    s.text(b0, 72, "when only this effect changed", "ink2", 11)
    y_end = top + rh * len(rows)
    for v in (0, 0.1, 0.2, 0.3, 0.4):
        s.line(xa(v), top - 4, xa(v), y_end, "axis" if v == 0 else "grid")
        s.text(xa(v), y_end + 15, f"+{100 * v:.0f}%", "ink2", 11, "middle", num=True)
    for v in (0, 0.05, 0.10, 0.15):
        s.line(xb(v), top - 4, xb(v), y_end, "axis" if v == 0 else "grid")
        s.text(xb(v), y_end + 15, f"+{100 * v:.0f}%", "ink2", 11, "middle", num=True)
    for i, (name, naive) in enumerate(rows):
        y = top + rh * i + rh / 2
        placebo = name in PLACEBOS
        s.text(lab, y + 4, name, "ink2" if placebo else "ink", 11.5, "end")
        kw = {"hollow": "s2s"} if placebo else {}
        s.dot(xa(naive), y, "s1", 4.5, tip=f"{name}: {signed(naive)} fight against fight", **kw)
        if name in e.index:
            f = float(e.loc[name, "median"]) - 1
            s.dot(xb(f), y, "s1", 4.5, tip=f"{name}: {signed(f, 2)} on a hit ({int(e.loc[name, 'n']):,} pairs)", **kw)
    s.text((a0 + a1) / 2, y_end + 32, "more damage per second with more of the effect", "ink2", 11, "middle")
    s.text((b0 + b1) / 2, y_end + 32, "change in a hit when the effect is added (critical hits)", "ink2", 11, "middle")
    save("fig2-two-methods", s)


# ---- figures 3 and 4: what each effect added ----

def fig_value(ctx, name, title, n_fights):
    u = pd.read_csv(os.path.join(OUT, "uplift.csv"))
    u = u[(u.ctx == ctx) & (u.scope == "boss")].set_index("effect")
    rows = []
    for key, label, pool in HEADLINE:
        if key not in u.index:
            continue
        r = u.loc[key]
        if key != POOL_ROW and r.realized < 0.002:
            continue
        rows.append((key, label, pool, r))
    rows.sort(key=lambda t: -t[3].realized)
    rh, top = 21, 62
    y_end = top + rh * len(rows)
    s = Svg(720, y_end + 46, title,
            f"For each effect: the share of boss damage it added at the uptime these groups kept, with the 95% "
            f"interval from resampling whole logs, and what it would have added if always up. {n_fights}.")
    lab_w, x0, x1, vmax = 268, 280, 630, 0.16

    def x(v):
        return x0 + min(v, vmax) / vmax * (x1 - x0)
    # legend
    s.bar(0, 26, 9, 10, "s1")
    s.line(18, 14, 30, 14, "whisk", 1.5)
    s.text(36, 18, "added over all fights (line: 95% interval)", "ink", 11.5)
    s.bar(296, 322, 9, 10, "s1l")
    s.text(328, 18, "more, if always up", "ink", 11.5)
    s.line(478, 14, 500, 14, "s1s", 2)
    s.dot(478, 14, "s1", 4)
    s.dot(500, 14, "s1", 4)
    s.text(510, 18, "a pool, by two methods", "ink", 11.5)
    s.text(0, 46, "Effect", "ink2", 11)
    s.text(lab_w, 46, "pool", "ink2", 11, "end")
    s.text(716, 46, "added", "ink2", 11, "end")
    for v in range(0, 17, 2):
        xv = x(v / 100)
        s.line(xv, top - 6, xv, y_end, "axis" if v == 0 else "grid")
        s.text(xv, y_end + 15, f"{v}%", "ink2", 11, "middle", num=True)
    s.text((x0 + x1) / 2, y_end + 34, "share of boss damage added, everything else as it was", "ink2", 11, "middle")
    for i, (key, label, pool, r) in enumerate(rows):
        yc = top + rh * i + rh / 2
        if key == POOL_ROW:
            est = sorted([r.chain_big_first, r.chain_small_first, r.realized])
            s.text(0, yc + 4, label, "ink", 12, italic=True)
            s.line(x(est[0]), yc, x(est[-1]), yc, "s1s", 2)
            s.dot(x(est[0]), yc, "s1", 4.5, tip=f"chained from the measured factors: {pc(est[0])}")
            s.dot(x(est[-1]), yc, "s1", 4.5, tip=f"cap model: {pc(est[-1])}")
            s.text(716, yc + 4, f"+{100 * est[0]:.1f} to {100 * est[-1]:.1f}%", "ink", 11.5, "end", num=True)
            continue
        s.text(0, yc + 4, label, "ink", 12)
        s.text(lab_w, yc + 4, pool, "ink2", 10.5, "end")
        tip = (f"{label}: +{pc(r.realized)} over all fights [{pc(r.lo)}, {pc(r.hi)}]; +{pc(r.full)} if always up; "
               f"uptime {pc(r.reach, 0)} of boss damage")
        xk, xf = x(r.realized), x(r.full)
        if xf - xk > 4:
            s.bar(xk + 2, xf, yc - 5, 10, "s1l", tip)
        s.bar(x0, xk, yc - 5, 10, "s1", tip)
        if r.hi - r.lo > 0 and x(r.hi) - x(r.lo) >= 3:
            s.line(x(r.lo), yc, x(r.hi), yc, "whisk", 1.5)
            s.line(x(r.lo), yc - 3, x(r.lo), yc + 3, "whisk", 1.5)
            s.line(x(r.hi), yc - 3, x(r.hi), yc + 3, "whisk", 1.5)
        s.text(716, yc + 4, f"+{100 * r.realized:.1f}%", "ink", 11.5, "end", num=True)
    save(name, s)


# ---- figure 6: the critical damage ceiling ----

def crit_rows(section):
    rows, on = [], False
    with open(os.path.join(OUT, "critmult.txt"), encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("== "):
                on = line.startswith(f"== {section}")
                continue
            m = re.match(r"\s*\((-?\d+), (\d+)\]\s+(\d+)\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)%\s+([\d.]+)%", line)
            if on and m:
                g = m.groups()
                rows.append(dict(lo=int(g[0]), hi=int(g[1]), n=int(g[2]), p25=float(g[5]), med=float(g[6]),
                                 p75=float(g[7]), cap=float(g[9]) / 100))
    return rows


def fig_crit():
    rows = crit_rows("large groups")
    labels = ["none" if r["hi"] == 0 else ("over 50" if r["hi"] >= 100 else f"{r['lo'] + 1} to {r['hi']}") for r in rows]
    s = Svg(720, 452, "Critical damage is one pool with a ceiling",
            "Top: the critical multiplier measured from pairs of a critical and a normal hit, by how many points of "
            "critical damage the group's effects put on the hit (median and middle half). It climbs from 72 and stops "
            "at 125, the cap of all but the holders of Above and Beyond, whose cap is 155. Bottom: the share of pairs exactly at 125.")
    x0, x1 = 60, 700
    step = (x1 - x0) / len(rows)
    xs = [x0 + step * (i + 0.5) for i in range(len(rows))]
    top, base, vlo, vhi = 56, 250, 40, 140

    def y(v):
        return base - (v - vlo) / (vhi - vlo) * (base - top)
    s.line(18, 14, 44, 14, "s1s", 2)
    s.dot(31, 14, "s1", 4.5)
    s.text(52, 18, "median of the measured critical damage", "ink", 11.5)
    s.rect(300, 8, 22, 12, "s1", rx=2)
    s.add('<rect x="300" y="8" width="22" height="12" rx="2" class="hole" fill-opacity="0.82"/>')
    s.text(330, 18, "middle half of the pairs", "ink", 11.5)
    for v in (40, 60, 80, 100, 120, 140):
        s.line(x0, y(v), x1, y(v), "grid")
        s.text(x0 - 8, y(v) + 4, f"{v}%", "ink2", 11, "end", num=True)
    s.line(x0, y(125), x1, y(125), "whisk", 1)
    s.text(x0 + 6, y(125) - 6, "the cap: 125%", "ink", 11.5, weight="600")
    s.polygon([(x, y(r["p75"])) for x, r in zip(xs, rows)] + [(x, y(r["p25"])) for x, r in reversed(list(zip(xs, rows)))], "s1", 0.14)
    s.polyline([(x, y(r["med"])) for x, r in zip(xs, rows)], "s1s")
    for x, r, lab in zip(xs, rows, labels):
        s.dot(x, y(r["med"]), "s1", 4.5, tip=f"{'no' if lab == 'none' else lab} points from the group: median {r['med']:.1f}%, middle half "
              f"{r['p25']:.1f} to {r['p75']:.1f}% ({r['n']:,} pairs)")
    s.text(xs[0], y(rows[0]["med"]) + 20, f"{rows[0]['med']:.0f}%", "ink", 11.5, "middle", num=True)
    s.text(xs[-1], y(rows[-1]["med"]) + 20, f"{rows[-1]['med']:.0f}%", "ink", 11.5, "middle", num=True)
    s.text(0, 40, "Extra damage of a critical hit over a normal one", "ink2", 11)
    # the share at the cap
    top2, base2 = 300, 392
    cmax = 0.5

    def y2(v):
        return base2 - v / cmax * (base2 - top2)
    s.text(0, top2 - 14, "Share of the pairs exactly at the cap", "ink2", 11)
    for v in (0, 0.25, 0.5):
        s.line(x0, y2(v), x1, y2(v), "axis" if v == 0 else "grid")
        s.text(x0 - 8, y2(v) + 4, f"{100 * v:.0f}%", "ink2", 11, "end", num=True)
    for x, r, lab in zip(xs, rows, labels):
        s.column(x - 11, 22, base2, y2(r["cap"]), "s1", tip=f"{'no' if lab == 'none' else lab} points from the group: {pc(r['cap'])} of pairs at the cap")
        s.text(x, base2 + 16, lab, "ink2", 11, "middle", num=True)
    for i in (len(rows) - 2, len(rows) - 1):
        s.text(xs[i], y2(rows[i]["cap"]) - 6, pc(rows[i]["cap"], 0), "ink", 11.5, "middle", num=True)
    s.text((x0 + x1) / 2, base2 + 36, "points of critical damage the group's effects put on the hit (12-player groups)", "ink2", 11, "middle")
    save("fig6-critical-ceiling", s)


# ---- figure 5: armour is one pool with a floor ----

def armour_rows():
    out, cur = {}, None
    with open(os.path.join(OUT, "armour_buckets.txt"), encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"(\S.*), (large|small) groups: (\d+) pairs", line)
            if m:
                cur = (m.group(1), m.group(2))
                out[cur] = []
                continue
            m = re.match(r"\s+(\d+)\+\s+(\d+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)\s+(\d+)", line)
            if m and cur:
                g = m.groups()
                out[cur].append(dict(lo=int(g[0]), n=int(g[1]), med=float(g[5]), model=float(g[7])))
    return out


def fig_armour():
    data = armour_rows()
    names = ["Major Breach", "Roar of Alkosh", "Minor Breach", "Crusher"]
    buckets = [0, 2000, 5000, 8000, 11000, 14000]
    blab = ["0", "2k", "5k", "8k", "11k", "14k"]
    s = Svg(720, 350, "Armour is one pool with a floor",
            "For four armour debuffs in 12-player groups: the factor on a hit measured among pairs, by how much "
            "resistance the other armour debuffs and Exploitation had already taken, against a resistance model "
            "(18,200 resistance, 500 per 1%, nothing below zero).")
    s.dot(8, 14, "s1", 4.5)
    s.text(18, 18, "measured: median over the pairs", "ink", 11.5)
    s.line(232, 14, 258, 14, "ctxs", 2)
    s.text(266, 18, "resistance model, same pairs", "ink", 11.5)
    pw, gap, x_first, top, base = 150, 20, 46, 104, 278
    vlo, vhi = 1.0, 1.2

    def y(v):
        return base - (v - vlo) / (vhi - vlo) * (base - top)
    for k, name in enumerate(names):
        px = x_first + k * (pw + gap)
        step = pw / len(buckets)
        s.text(px, top - 32, name, "ink", 12, weight="600")
        for v in (1.0, 1.05, 1.10, 1.15, 1.20):
            s.line(px, y(v), px + pw, y(v), "axis" if v == 1.0 else "grid")
            if k == 0:
                s.text(px - 6, y(v) + 4, f"×{v:.2f}", "ink2", 11, "end", num=True)
        rows = {r["lo"]: r for r in data.get((name, "large"), [])}
        pts_model = [(px + step * (i + 0.5), y(rows[b]["model"])) for i, b in enumerate(buckets) if b in rows]
        s.polyline(pts_model, "ctxs")
        for i, b in enumerate(buckets):
            s.text(px + step * (i + 0.5), base + 15, blab[i], "ink2", 10.5, "middle", num=True)
            if b in rows:
                r = rows[b]
                s.dot(px + step * (i + 0.5), y(r["med"]), "s1", 4.5,
                      tip=f"{name}, others have removed {b:,} or more: ×{r['med']:.4f} measured, ×{r['model']:.4f} model ({r['n']:,} pairs)")
        first = rows[min(rows)]
        last = rows[max(rows)]
        s.text(px, top - 16, f"×{first['med']:.3f} falling to ×{last['med']:.3f}", "ink2", 11, num=True)
    s.text(0, 44, "Factor on a hit when the debuff is added", "ink2", 11)
    s.text(360, base + 38, "resistance already taken by the other armour debuffs and Exploitation (at least)", "ink2", 11, "middle")
    s.text(360, base + 56, "A trial or dungeon monster has 18,200; each 500 takes 1% off a hit.", "ink2", 11, "middle")
    save("fig5-armour-floor", s)


# ---- figure 7: who provides them ----

def fig_providers():
    p = pd.read_csv(os.path.join(OUT, "provided.csv"))
    col = "from others, of the reach"
    names = ["Lucent Echoes", "Pearlescent Ward", "Powerful Assault", "Major Force", "Major Slayer", "Major Courage",
             "Minor Brutality or Sorcery", "Major Berserk", "Minor Courage", "Minor Savagery or Prophecy",
             "Minor Berserk", "Major Brutality or Sorcery", "Minor Force", "Aura of Pride"]
    t = p[p.ctx == "12 vet trial"].set_index("effect")
    v = p[p.ctx == "2-4 vet"].set_index("effect")
    rows = [(n, float(t.loc[n, col]), float(v.loc[n, col]) if n in v.index else None, float(t.loc[n, "reach"]),
             float(v.loc[n, "reach"]) if n in v.index else None) for n in names if n in t.index]
    rows.sort(key=lambda r: -r[1])
    rh, top = 22, 50
    y_end = top + rh * len(rows)
    s = Svg(720, y_end + 44, "Who a buff came from",
            "Of the boss damage dealt under each buff, the share where another player's copy of the buff stood, in "
            "12-player veteran trials and in 2 to 4 player veteran content.")
    x0, x1 = 210, 690

    def x(val):
        return x0 + val * (x1 - x0)
    s.dot(8, 14, "s1", 4.5)
    s.text(18, 18, "12-player veteran trials", "ink", 11.5)
    s.dot(178, 14, "s1l", 4.5)
    s.text(188, 18, "2 to 4 players, veteran", "ink", 11.5)
    for val in (0, 0.25, 0.5, 0.75, 1.0):
        s.line(x(val), top - 6, x(val), y_end, "axis" if val == 0 else "grid")
        s.text(x(val), y_end + 15, f"{100 * val:.0f}%", "ink2", 11, "middle", num=True)
    s.text((x0 + x1) / 2, y_end + 34, "share of the damage dealt under the buff where someone else's copy stood", "ink2", 11, "middle")
    labelled = {"Major Brutality or Sorcery", "Minor Berserk", "Minor Savagery or Prophecy", "Major Courage"}
    for i, (n, tv, sv, tr, sr) in enumerate(rows):
        yc = top + rh * i + rh / 2
        s.text(x0 - 12, yc + 4, n, "ink", 12, "end")
        if sv is not None and sr and sr > 0.02:
            s.line(x(tv), yc, x(sv), yc, "ctxs", 1.5)
            s.dot(x(sv), yc, "s1l", 4.5, tip=f"{n}, 2 to 4 players: {pc(sv, 0)} from someone else")
        s.dot(x(tv), yc, "s1", 4.5, tip=f"{n}, trials: {pc(tv, 0)} from someone else")
        if n in labelled and sv is not None:
            if abs(tv - sv) < 0.08:
                s.text(x(min(tv, sv)) - 10, yc + 4, f"{pc(tv, 0)} in both" if round(100 * tv) == round(100 * sv)
                       else f"{pc(sv, 0)} and {pc(tv, 0)}", "ink", 11, "end", num=True)
            else:
                s.text(x(tv) + 9, yc + 4, pc(tv, 0), "ink", 11, num=True)
                s.text(x(sv) - 9, yc + 4, pc(sv, 0), "ink", 11, "end", num=True)
    save("fig7-providers", s)


if __name__ == "__main__":
    fig_pair_method()
    fig_two_methods()
    fig_value("12 vet trial", "fig3-value-trials", "What each effect added to boss damage: 12-player veteran trials",
              "1,175 boss fights in 189 logs")
    fig_value("2-4 vet", "fig4-value-small-groups", "What each effect added to boss damage: 2 to 4 players, veteran",
              "441 boss fights in 86 logs")
    fig_crit()
    fig_armour()
    fig_providers()
