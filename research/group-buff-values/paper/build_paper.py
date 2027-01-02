"""Build the paper from paper.src.md and the survey's outputs.

  paper.md         the same text for GitHub: tables filled in, figures as image links
  paper.html       one self-contained page: the figures inline, light and dark themes, print styles
  paper.site.html  the same page as the project's site serves it (site/<slug>/index.html): a bar back
                   to the home page, a canonical address and link-preview tags, with {{site_url}}
                   left for scripts/build_site.py to fill
  (paper.pdf       is printed from paper.html by print_pdf.ps1: see README.md)

Neither page asks another server for anything: system fonts, no script.

The source is Markdown with three additions:
  {{T|Major Breach|kept}}   a figure from out/uplift.csv, boss hits (T trials, S 2 to 4 players
                            veteran, N normal; kept lo hi ci full reach chainlo chainhi model own5
                            pooled meas; the effect POOL is the group's critical damage row).
                            For an effect on armour also mkept and mfull, the resistance model's two
                            figures from out/armour_model.csv, and frange, "if always up" as the
                            span of the two estimates (for any other effect frange is full).
                            From out/brought.csv, what it added in the fights that had it: bret,
                            brange (both armour estimates), bci, bup (its uptime in those fights),
                            bfights (share of fights), bn and blogs (the count of those fights and
                            of the logs they came from), bdd (that gain as a share of one damage
                            dealer's damage), bxt and bxh (as a multiple of one tank's or healer's).
                            From out/roles_all.csv, who applied it in the boss fights: rtank rheal rdd
                            rsup rwho rn. From out/carriers.csv, its damage-dealer carriers against
                            their peers: cratio cmid cpool ccost cci cfights clogs cpeople, and
                            chealing, the fights whose carrier did a fifth or more of the healing.
                            From out/provided.csv, of the damage dealt under a buff: pothers, the share
                            with another player's copy standing, and pown, with the player's own only.
  {{T|roles|moved}}         the most any role's share of an effect's applications moves, in points, when
                            every fight of the context is counted and not the boss fights alone
  {{T|role:tank|share}}     one player's share of a fight's boss damage, from out/role_damage.csv
                            (roles tank, healer, damage dealer; fields share p25 p75 mean players)
  {{K|kg/T/gaps|n}}         a figure of the status knife's outputs: sk is out/status_knife.json, kg
                            out/knife_gaps.json, wa out/wild_adaptation.json rg out/glyphic_strength.json, rc out/glyphic_checks.json and
                            zx out/zen_exploit_checks.json. The path walks the
                            file (T and S are the contexts), "a:b" divides one figure by another,
                            and dd/T is a damage dealer's share of the boss damage. Formats: n a
                            count; p0 p1 p2 a percentage; a1 the same without its sign; i1 a bare
                            percentage for an interval; x2 x3 x4 a factor; f1 f2 f3 a number
  [[table:name]]            a table written here from the outputs
  [[figure:name|caption]]   a figure from figures/name.svg, numbered in order

Run: python -X utf8 make_figures.py && python -X utf8 build_paper.py
"""
import html
import json
import math
import os
import re
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
OUT = os.path.join(ROOT, "out")
sys.path.insert(0, HERE)
from make_figures import HEADLINE, PLACEBOS, POOL_ROW, STYLE, armour_rows, crit_rows, naive_rows  # noqa: E402

CTX = {"T": "12 vet trial", "S": "2-4 vet", "N": "2-4 normal"}
ALIAS = {"POOL": POOL_ROW, "HORN": "Aggressive Horn (the larger pools)"}
KINDS = {"armour": "armour, by band", "crit": "critical damage, by band",
         "taken": "damage taken, exact", "person": "per player and skill",
         "chance": "critical chance, expected size", "horn": "one measured factor"}
BY_NUMBER = {"Touch of Z'en": "damage taken, counted at each hit"}                 # valued by a number counted at each hit
U = pd.read_csv(os.path.join(OUT, "uplift.csv"))
U = U[U.scope == "boss"]
E = pd.read_csv(os.path.join(OUT, "effects.csv"))
P = pd.read_csv(os.path.join(OUT, "provided.csv"))
AM = pd.read_csv(os.path.join(OUT, "armour_model.csv")).set_index(["ctx", "scope"])
B = pd.read_csv(os.path.join(OUT, "brought.csv"))                              # what an effect added in the fights that had it
R = pd.read_csv(os.path.join(OUT, "roles_all.csv")).set_index(["ctx", "effect"])       # who applied it
RD = pd.read_csv(os.path.join(OUT, "role_damage.csv")).set_index(["ctx", "role"])      # one player's share of the boss damage
CA = pd.read_csv(os.path.join(OUT, "carriers.csv")).set_index(["ctx", "effect"])       # a debuff's one damage-dealer carrier, against peers
KNIFE = {}                                                                             # the status knife's three outputs
for _key, _name in (("sk", "status_knife"), ("kg", "knife_gaps"), ("wa", "wild_adaptation"), ("rg", "glyphic_strength"), ("rc", "glyphic_checks"), ("zx", "zen_exploit_checks"), ("zg", "zen_exploit_gaps")):
    with open(os.path.join(OUT, _name + ".json"), encoding="utf-8") as _fh:
        KNIFE[_key] = json.load(_fh)
missing = []
NBSP = chr(0xA0)


def pct(x, digits=1):
    return "" if pd.isna(x) else f"{100 * x:.{digits}f}%"


def urow(ctx, effect):
    r = U[(U.ctx == ctx) & (U.effect == effect)]
    return r.iloc[0] if len(r) else None


def model_armour(ctx, effect, which):
    """The resistance model's figure for an effect on armour ('realized' or 'full'), or None."""
    col = f"{effect}: {which}"
    return float(AM.loc[(ctx, "boss"), col]) if col in AM.columns and (ctx, "boss") in AM.index else None


def span(lo, hi):
    """'5.2 to 7.1%', or one figure when the two round alike."""
    a, b = f"{100 * lo:.1f}", f"{100 * hi:.1f}"
    return f"{a}%" if a == b else f"{a} to {b}%"


def full_span(ctx, r):
    """'If always up' as (lower, higher): the banded figure and, for an effect on armour, the model's."""
    m = model_armour(ctx, r.effect, "full") if r.kind == "armour" else None
    return tuple(sorted([r.full, m])) if m is not None else (r.full, r.full)


def brow(ctx, effect):
    """The effect's row of brought.csv in a context, or None."""
    r = B[(B.ctx == ctx) & (B.effect == effect)]
    return r.iloc[0] if len(r) else None


# A row valued only where the buff came from another player: the roles are those of every application
# of the buff, the players' own included, so the cell is marked and the table says so underneath
ROLE_ROW = {"Minor Force (from someone else)": "Minor Force"}
ROLE_MARK = "\u2020"
ROLE_NOTE = ROLE_MARK + " Of every application of Minor Force, the players' own included."


def applied_by(ctx, effect):
    """'healers 95%' or 'tanks 60%, damage dealers 36%': the roles with a fifth or more of the applications."""
    mark = ROLE_MARK if effect in ROLE_ROW else ""
    effect = ROLE_ROW.get(effect, effect)
    if (ctx, effect) not in R.index:
        return ""
    r = R.loc[(ctx, effect)]
    parts = sorted([(r["tank"], "tanks"), (r["healer"], "healers"), (r["damage dealer"], "damage dealers")], reverse=True)
    text = ", ".join(f"{name} {100 * v:.0f}%".replace(" ", NBSP) for v, name in parts if v >= 0.20)   # breaks after a comma only
    return text + mark if text else ""


def appliers(ctx, effect):
    """'1' or '3 (2 to 3)': players applying it in a fight, the median and the middle half; a half is kept ('3.5')."""
    if (ctx, effect) not in R.index:
        return ""
    r = R.loc[(ctx, effect)]
    lo, med, hi = (f"{r[c]:.0f}" if float(r[c]).is_integer() else f"{r[c]:.1f}"
                   for c in ("appliers_p25", "appliers_median", "appliers_p75"))
    return med if lo == hi else f"{med} ({lo} to {hi})"


def returned_span(ctx, r, b):
    """What the effect added in the fights that had it, as (lower, higher).

    For an effect on armour the second estimate is the banded figure scaled by the resistance model's share
    of it over the whole context (model realized / banded realized): both sums run over the hits the
    effect stood on, and nearly all of those are in the fights that had it.
    """
    m = model_armour(ctx, r.effect, "realized") if r.kind == "armour" else None
    if m is None or not r.realized:
        return (b.returned, b.returned)
    return tuple(sorted([b.returned, b.returned * m / r.realized]))


def pool_span(ctx):
    """The critical damage pool in the fights that had it, as (lower, higher): the three estimates of the
    value table (the cap model and the two chains), each scaled to those fights."""
    p, pb = urow(ctx, POOL_ROW), brow(ctx, POOL_ROW)
    if p is None or pb is None:
        return None
    est = sorted(x * pb.returned / p.realized for x in (p.chain_big_first, p.chain_small_first, p.realized))
    return est[0], est[-1]


def span0(lo, hi):
    """'40 to 44%' with no decimals, or one figure when the two round alike."""
    a, b = f"{100 * lo:.0f}", f"{100 * hi:.0f}"
    return f"{a}%" if a == b else f"{a} to {b}%"


def minus(text):
    """A real minus sign for a negative figure."""
    return text.replace("-", "\u2212")


def knife_figure(path):
    """One number of the status knife's outputs: 'kg/T/gain_mixed/kept', or 'dd/T' for a damage dealer's share."""
    parts = path.split("/")
    if parts[0] == "dd":
        return float(RD.loc[(CTX[parts[1]], "damage dealer")].share_median)
    node = KNIFE[parts[0]]
    for part in parts[1:]:
        node = node[int(part)] if isinstance(node, list) else node[CTX.get(part, part)]
    return float(node)


KNIFE_FORMATS = {"n": lambda x: f"{x:,.0f}", "p0": lambda x: minus(f"{100 * x:.0f}%"), "p1": lambda x: minus(f"{100 * x:.1f}%"),
                 "p2": lambda x: minus(f"{100 * x:.2f}%"), "a1": lambda x: f"{100 * abs(x):.1f}%", "i1": lambda x: minus(f"{100 * x:.1f}"),
                 "i0": lambda x: minus(f"{100 * x:.0f}"), "i2": lambda x: minus(f"{100 * x:.2f}"), "s1": lambda x: minus(f"{100 * x:+.1f}%"),
                 "x2": lambda x: f"\u00d7{x:.2f}", "x3": lambda x: f"\u00d7{x:.3f}", "x4": lambda x: f"\u00d7{x:.4f}",
                 "f1": lambda x: f"{x:.1f}", "f2": lambda x: f"{x:.2f}", "f3": lambda x: f"{x:.3f}"}


def knife_value(path, fmt):
    """'a' or 'a:b' (a over b) of the status knife's outputs, in one of KNIFE_FORMATS."""
    num, _, den = path.partition(":")
    return KNIFE_FORMATS[fmt](knife_figure(num) / (knife_figure(den) if den else 1.0))


def placeholder(m):
    code, effect, field = (m.group(1).split("|") + ["", ""])[:3]
    if code == "K":
        try:
            return knife_value(effect, field)
        except (KeyError, IndexError, ValueError):
            missing.append(m.group(0))
            return m.group(0)
    ctx = CTX.get(code, code)
    if effect.startswith("role:"):
        key = (ctx, effect[5:])
        if key in RD.index and field in ("share", "p25", "p75", "mean", "players"):
            d = RD.loc[key]
            return {"share": pct(d.share_median), "p25": pct(d.share_p25), "p75": pct(d.share_p75), "mean": pct(d.share_mean),
                    "players": f"{d.players_median:.0f}"}[field]
        missing.append(m.group(0))
        return m.group(0)
    if effect == "roles" and field == "moved":
        d = R[(R.index.get_level_values("ctx") == ctx) & (R.fights >= ORDER_MIN_FIGHTS)]
        most = max((d[c] - d[c + '_all']).abs().max() for c in ('tank', 'healer', 'damage dealer'))
        return f"{math.ceil(100 * most - 1e-9)}"   # "by more than N points": rounded up, so the sentence holds
    r = urow(ctx, ALIAS.get(effect, effect))
    if r is None:
        missing.append(m.group(0))
        return m.group(0)
    b = brow(ctx, r.effect)
    if field in ("pothers", "pown"):
        p = P[(P.ctx == ctx) & (P.effect == r.effect)]
        if len(p):
            others = float(p.iloc[0]["from others, of the reach"])
            return {"pothers": pct(others, 0), "pown": pct(1 - others, 0)}[field]
    if field in ("bret", "brange", "bci", "bup", "bfights", "bn", "blogs", "bdd", "bxt", "bxh") and b is not None:
        lo, hi = pool_span(ctx) if r.effect == POOL_ROW else returned_span(ctx, r, b)
        dd, tank, heal = (RD.loc[(ctx, x)].share_median if (ctx, x) in RD.index else float("nan") for x in ("damage dealer", "tank", "healer"))
        return {"bret": pct(b.returned), "brange": span(lo, hi), "bci": f"[{100 * b.lo:.1f}, {100 * b.hi:.1f}]", "bup": pct(b.uptime, 0),
                "bfights": pct(b.fights_share, 0), "bn": f"{int(b.fights_brought):,}", "blogs": f"{int(b.logs)}",
                "bdd": span0(lo / dd, hi / dd), "bxt": f"{lo / tank:.0f}", "bxh": f"{lo / heal:.0f}"}[field]
    if field in ("rtank", "rheal", "rdd", "rsup", "rwho", "rn") and (ctx, r.effect) in R.index:
        role = R.loc[(ctx, r.effect)]
        return {"rtank": pct(role["tank"], 0), "rheal": pct(role["healer"], 0), "rdd": pct(role["damage dealer"], 0),
                "rsup": pct(role["supporters"], 0), "rwho": applied_by(ctx, r.effect), "rn": appliers(ctx, r.effect)}[field]
    if field in ("cratio", "cmid", "cpool", "ccost", "cci", "cfights", "clogs", "cpeople", "chealing") and (ctx, r.effect) in CA.index:
        c = CA.loc[(ctx, r.effect)]
        return {"cratio": f"{c.ratio_median:.2f}", "cmid": f"{c.ratio_p25:.2f} to {c.ratio_p75:.2f}", "cpool": f"{c.ratio_pooled:.2f}",
                "ccost": minus(pct(c.cost)), "cci": minus(f"[{100 * c.cost_lo:.1f}, {100 * c.cost_hi:.1f}]"),
                "cfights": f"{int(c.fights):,}", "clogs": f"{int(c.logs)}", "cpeople": f"{int(c.carriers)}",
                "chealing": f"{int(c.healing_fights)}"}[field]
    chain = sorted([r.chain_big_first, r.chain_small_first])
    values = {"kept": pct(r.realized), "lo": pct(r.lo), "hi": pct(r.hi), "full": pct(r.full),
              "ci": f"[{100 * r.lo:.1f}, {100 * r.hi:.1f}]", "reach": pct(r.reach, 0),
              "chainlo": pct(chain[0]), "chainhi": pct(chain[1]), "model": pct(r.model),
              "own5": pct(r.model_own5), "pooled": pct(r.pooled), "meas": pct(r.at_measured),
              "mkept": pct(model_armour(ctx, r.effect, "realized")), "mfull": pct(model_armour(ctx, r.effect, "full")),
              "frange": span(*full_span(ctx, r))}
    if field not in values or not values[field]:
        missing.append(m.group(0))
        return m.group(0)
    return values[field]


# ---- tables written from the outputs ----

def table_value():
    rows = ["| Effect | Pool | Trials: uptime | added over all fights [95%] | if always up | 4 players: uptime | added over all fights [95%] | if always up |",
            "|---|---|---:|---:|---:|---:|---:|---:|"]
    order = []
    for key, label, pool in HEADLINE:
        t = urow(CTX["T"], key)
        if t is not None:
            order.append((-t.realized, key, label, pool))
    for _, key, label, pool in sorted(order):
        cells = []
        for code in ("T", "S"):
            r = urow(CTX[code], key)
            if r is None or (key != POOL_ROW and (r.realized < 0.0005 or too_few(CTX[code], key))):   # Appendix A's rule: no figure under 0.05%
                cells += ["", "", ""]
            elif key == POOL_ROW:
                est = sorted([r.chain_big_first, r.chain_small_first, r.realized])
                cells += [pct(r.reach, 0), f"**+{100 * est[0]:.1f} to {100 * est[-1]:.1f}%**", ""]
            else:
                bold = "**" if label in ("Major Breach", "Major Courage") else ""
                cells += [pct(r.reach, 0), f"{bold}+{pct(r.realized)}{bold} [{100 * r.lo:.1f}, {100 * r.hi:.1f}]", f"+{pct(r.full)}"]
        name = f"*{label}*" if key == POOL_ROW else label
        rows.append(f"| {name} | {pool} | " + " | ".join(cells) + " |")
    t_all = AM.loc[(CTX["T"], "boss"), "all armour debuffs: realized"]
    s_all = AM.loc[(CTX["S"], "boss"), "all armour debuffs: realized"]
    rows.append(f"| *Every armour debuff together (resistance model)* | armour | | +{pct(t_all)} | | | +{pct(s_all)} | |")
    return "\n".join(rows)


ORDER_MIN_FIGHTS, ORDER_MIN_LOGS = 20, 5   # an effect that fewer fights or logs than this had gets no row


def too_few(ctx, effect):
    """Whether too few fights or logs of a context had the effect for a figure there (the order table's own minimum)."""
    b = brow(ctx, effect)
    return b is not None and (b.fights_brought < ORDER_MIN_FIGHTS or b.logs < ORDER_MIN_LOGS)


def order_items(ctx):
    """The effects a group can bring, by what each added in the fights that had it, and those left out."""
    labels = {key: label for key, label, _pool in HEADLINE}
    t = U[(U.ctx == ctx) & (U.kind != "placebo") & (U.effect != POOL_ROW)]
    t = t[~t.effect.str.contains("the player's own", regex=False)]
    items, left = [], []
    for _, r in t.iterrows():
        b = brow(ctx, r.effect)
        if b is None:
            continue
        label = labels.get(r.effect, r.effect)
        if b.fights_brought < ORDER_MIN_FIGHTS or b.logs < ORDER_MIN_LOGS or pd.isna(b.lo):
            left.append((label, int(b.fights_brought), int(b.logs)))
            continue
        items.append((returned_span(ctx, r, b), label, r, b))
    items.sort(key=lambda x: -x[0][0])
    return items, left


def table_order(code):
    """What to prioritise: each effect by the boss DPS it added in the fights that had it.

    Ranked by the lower estimate where there are two (the effects on armour). Beside the gain: how many
    fights had it, its uptime in them, the ceiling over the whole context, and who applied it. A buff a
    player gives only themselves is left out, and so is an effect that under ORDER_MIN_FIGHTS fights or
    ORDER_MIN_LOGS logs had. The group's critical damage is a pool of several of the rows, so it is the
    last row and has no rank.
    """
    ctx = CTX[code]
    labels = {key: label for key, label, _pool in HEADLINE}
    items, left = order_items(ctx)
    rows = ["| Rank | Effect | Boss DPS gained in fights that had it | Fights that had it | Uptime in those fights | Gain if always up | Who applied it (share of applications) | Players applying it per fight |",
            "|---:|---|---:|---:|---:|---:|---|---:|"]
    for k, ((lo, hi), label, r, b) in enumerate(items, 1):
        two = f"{100 * lo:.1f}" != f"{100 * hi:.1f}"     # two estimates that differ: show both, else the figure and its interval
        got = f"+{span(lo, hi)}" if two else f"+{pct(b.returned)} [{100 * b.lo:.1f}, {100 * b.hi:.1f}]"
        rows.append(f"| {k} | {label} | {got} | {pct(b.fights_share, 0)} | {pct(b.uptime, 0)} | +{span(*full_span(ctx, r))} | "
                    f"{applied_by(ctx, r.effect)} | {appliers(ctx, r.effect)} |")
    pool, pb = pool_span(ctx), brow(ctx, POOL_ROW)
    if pool is not None:
        rows.append(f"| | *{labels[POOL_ROW]} (a pool of several rows: not ranked)* | +{span(*pool)} | "
                    f"{pct(pb.fights_share, 0)} | {pct(pb.uptime, 0)} | | | |")
    tail = ""
    if any(r.effect in ROLE_ROW for _span, _label, r, _b in items):
        tail += "\n\n" + ROLE_NOTE
    if left:
        tail += ("\n\nLeft out, in too few fights or logs to give a figure: "
                 + ", ".join(f"{label} ({fights} fights in {logs} logs)" for label, fights, logs in sorted(left, key=lambda x: -x[1])) + ".")
    return "\n".join(rows) + tail


CARRIER_MIN_FIGHTS, CARRIER_MIN_SHARE = 30, 0.80


def table_carriers(code):
    """Target effects one damage dealer carries: what each added, and what its carriers dealt against their peers."""
    ctx = CTX[code]
    dd = RD.loc[(ctx, "damage dealer")].share_median
    rows = ["| Effect | Boss DPS gained in fights that had it | Worth having unless it costs its carrier more than this share of a typical damage dealer's damage | "
            "Its carriers' boss damage, against the median other damage dealer of the fight | That shortfall, of the group's boss damage [95%] | "
            "Fights | Logs | Carriers |", "|---|---:|---:|---:|---:|---:|---:|---:|"]
    items, _left = order_items(ctx)
    for (lo, hi), label, r, b in items:
        key = (ctx, r.effect)
        if key not in CA.index or key not in R.index or R.loc[key]["damage dealer"] < CARRIER_MIN_SHARE:
            continue
        c = CA.loc[key]
        if c.fights < CARRIER_MIN_FIGHTS or pd.isna(c.cost_lo):
            continue
        rows.append(f"| {label} | +{span(lo, hi)} | {span0(lo / dd, hi / dd)} | ×{c.ratio_median:.2f} (middle half {c.ratio_p25:.2f} to {c.ratio_p75:.2f}) | "
                    + minus(f"{pct(c.cost)} [{100 * c.cost_lo:.1f}, {100 * c.cost_hi:.1f}]") + f" | {int(c.fights):,} | {int(c.logs)} | {int(c.carriers)} |")
    return "\n".join(rows)


def table_roles():
    """Who applied each effect in the boss fights: shares of applications by the applier's guessed role, and players applying it per fight."""
    t, s = CTX["T"], CTX["S"]
    labels = {key: label for key, label, _pool in HEADLINE}
    rows = ["| Effect | Trials: tanks | healers | damage dealers | players applying it per fight | 4 players: tanks | healers | damage dealers | players applying it per fight |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    names = [e for c, e in R.index if c == t]
    for e in sorted(names, key=lambda e: -R.loc[(t, e)]["supporters"]):
        a = R.loc[(t, e)]
        cells = [pct(a["tank"], 0), pct(a["healer"], 0), pct(a["damage dealer"], 0), appliers(t, e)]
        if (s, e) in R.index and R.loc[(s, e)]["fights"] >= ORDER_MIN_FIGHTS:
            b = R.loc[(s, e)]
            cells += [pct(b["tank"], 0), pct(b["healer"], 0), pct(b["damage dealer"], 0), appliers(s, e)]
        else:
            cells += ["", "", "", ""]
        rows.append(f"| {labels.get(e, e)} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def table_value_all(code):
    ctx = CTX[code]
    t = U[(U.ctx == ctx) & (U.kind != "placebo")].sort_values("realized", ascending=False)
    rows = ["| Effect | How valued | Uptime | Mean factor while up | Added over all fights [95%] | If always up | A second estimate |",
            "|---|---|---:|---:|---:|---:|---|"]
    for _, r in t.iterrows():
        if r.realized < 0.0005:
            continue
        second = ""
        if r.kind == "armour" and f"{r.effect}: realized" in AM.columns:
            second = f"resistance model {pct(AM.loc[(ctx, 'boss'), r.effect + ': realized'])}, {pct(AM.loc[(ctx, 'boss'), r.effect + ': full'])} if always up"
        elif r.effect == POOL_ROW:
            ch = sorted([r.chain_big_first, r.chain_small_first])
            second = f"cap model here; with 5 more own points {pct(r.model_own5)}; chained from measured factors {pct(ch[0])} to {pct(ch[1])}"
        elif r.kind == "crit" and not pd.isna(r.model):
            second = f"cap model {pct(r.model)}"
        elif r.kind == "person" and not pd.isna(r.pooled):
            second = f"one pooled factor {pct(r.pooled)}"
        elif r.kind == "chance":
            second = f"at the measured points {pct(r.at_measured)}"
        full = "" if r.effect == POOL_ROW else pct(r.full)
        rows.append(f"| {r.effect} | {BY_NUMBER.get(r.effect, KINDS.get(r.kind, r.kind))} | {pct(r.reach)} | ×{r.factor:.4f} | {pct(r.realized)} [{100 * r.lo:.1f}, {100 * r.hi:.1f}] | {full} | {second} |")
    pl = U[(U.ctx == ctx) & (U.kind == "placebo")].sort_values("realized", ascending=False)
    tail = ""
    if len(pl):
        tail = (f"\n\nThe floor for this table: {len(pl)} placebos through the same arithmetic \"added\" up to {100 * pl.realized.max():.2f}% "
                f"({', '.join(f'{r.effect} {100 * r.realized:.2f}%' for r in pl.head(3).itertuples())}).")
    return "\n".join(rows) + tail


def table_versions():
    want = ["Major Breach", "Minor Breach", "Crusher", "Major Vulnerability", "Minor Vulnerability", "Major Courage",
            "Powerful Assault", "Major Slayer", "Major Berserk", "Minor Berserk", "Major Force", "Lucent Echoes",
            "Minor Brittle", "Pearlescent Ward", "Aura of Pride"]
    got, on = {}, False
    with open(os.path.join(OUT, "checks.txt"), encoding="utf-8") as fh:
        for line in fh:
            if line.startswith("== factor by game version"):
                on = True
                continue
            if on and line.startswith("== "):
                break
            m = re.match(r"\s{2}(\S.*?)\s{2,}((?:[\d.]+ n=\s*\d+\s*)+)$", line)
            if on and m:
                got[m.group(1)] = re.findall(r"([\d.]+) n=\s*(\d+)", m.group(2))
    rows = ["| Effect | 11.2 | 11.3 | 12.0 | 12.1 |", "|---|---:|---:|---:|---:|"]
    for name in want:
        if name not in got:
            missing.append(f"versions:{name}")
            continue
        rows.append(f"| {name} | " + " | ".join(f"×{float(f):.4f} ({int(n):,})" for f, n in got[name]) + " |")
    return "\n".join(rows)


def table_crit():
    rows = ["| Points from the group on the hit | Pairs | Measured critical damage: median | Middle half | Pairs exactly at 125 |",
            "|---|---:|---:|---:|---:|"]
    for r in crit_rows("large groups"):
        lab = "none" if r["hi"] == 0 else ("over 50" if r["hi"] >= 100 else f"{r['lo'] + 1} to {r['hi']}")
        rows.append(f"| {lab} | {r['n']:,} | {r['med']:.1f}% | {r['p25']:.1f} to {r['p75']:.1f}% | {pct(r['cap'])} |")
    return "\n".join(rows)


def table_armour():
    data = armour_rows()
    labels = {0: "under 2,000", 2000: "2,000 to 5,000", 5000: "5,000 to 8,000", 8000: "8,000 to 11,000",
              11000: "11,000 to 14,000", 14000: "14,000 or more"}
    names = ["Major Breach", "Roar of Alkosh", "Minor Breach", "Crusher"]
    rows = ["| Resistance the other effects on armour had taken | " + " | ".join(names) + " |", "|---|" + "---:|" * len(names)]
    for b, lab in labels.items():
        cells = []
        for n in names:
            r = {x["lo"]: x for x in data.get((n, "large"), [])}.get(b)
            cells.append(f"×{r['med']:.3f} (model ×{r['model']:.3f}; {r['n']:,})" if r else "")
        rows.append(f"| {lab} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def table_providers():
    col = "from others, of the reach"
    names = ["Lucent Echoes", "Pearlescent Ward", "Powerful Assault", "Major Force", "Major Slayer", "Major Courage",
             "Minor Brutality or Sorcery", "Major Berserk", "Minor Courage", "Minor Savagery or Prophecy",
             "Minor Berserk", "Major Brutality or Sorcery", "Minor Force", "Aura of Pride"]
    t = P[P.ctx == CTX["T"]].set_index("effect")
    s = P[P.ctx == CTX["S"]].set_index("effect")
    rows = ["| Buff | Trials: uptime | the player's own copy only | someone else's only | both | the log does not say | share from someone else | 4 players: uptime | share from someone else |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    others = "other's only"
    for n in sorted((x for x in names if x in t.index), key=lambda x: -t.loc[x, col]):
        r = t.loc[n]
        small = f"{pct(s.loc[n, 'reach'], 0)} | {pct(s.loc[n, col], 0)}" if n in s.index else " | "
        rows.append(f"| {n} | {pct(r['reach'], 0)} | {pct(r['own only'])} | {pct(r[others])} | {pct(r['both'])} | {pct(r['neither known'])} | {pct(r[col], 0)} | {small} |")
    return "\n".join(rows)


def table_naive():
    e = E[(E.group == "large") & (E.hits == "critical")].set_index("effect")
    rows = ["| Effect | Kind | Fight against fight | Hit against hit (pairs) |", "|---|---|---:|---:|"]
    for name, v in sorted(naive_rows(), key=lambda r: -r[1]):
        kind = "placebo" if name in PLACEBOS else "read by the formula"
        pair = minus(f"{100 * (float(e.loc[name, 'median']) - 1):+.2f}%") + f" ({int(e.loc[name, 'n']):,})" if name in e.index else ""
        rows.append(f"| {name} | {kind} | {minus(f'{100 * v:+.1f}%')} | {pair} |")
    return "\n".join(rows)


def table_knife():
    """The status knife's short-gap test in trials: the 4 seconds on each side of a gap against the gap, each gap
    against its own edges. The gaps' column is the gaps' rates on their edges' hits or seconds."""
    g = KNIFE["kg"][CTX["T"]]
    m = g["moment"]

    def ratio(r):
        return f"×{r['ratio']:.2f} [{r['lo']:.2f}, {r['hi']:.2f}]"

    def points(r):
        return minus(f"{100 * r['diff']:+.1f} points [{100 * r['lo']:+.1f}, {100 * r['hi']:+.1f}]")

    def row(label, r, fmt, last):
        return f"| {label} | {fmt(r['with'])} | {fmt(r['gap'])} | {last(r)} |"
    c = g["count"]
    rows = ["| On a trial boss | With the debuff | In the gaps | Ratio or difference [95%] |", "|---|---:|---:|---:|",
            row("Sundered, Chilled, Concussion, Overcharged or Diseased applied, per ordinary hit", g["proc_rate"], "{:.3f}".format, ratio),
            row("The same, by the players who did not throw the knife", g["proc_rate_others"], "{:.3f}".format, ratio),
            row("Those five effects' damage, per ordinary hit", g["proc_per_hit"], "{:,.0f}".format, ratio),
            row("Damage of Burning, Poisoned and Hemorrhaging, per second", g["dot_per_second"], "{:,.0f}".format, ratio),
            row("All eight status effects' damage, of boss damage", g["all_damage"], pct, ratio),
            f"| Status effects standing on the boss, of eight | {c['with']:.2f} | {c['gap']:.2f} | " + minus(f"{c['diff']:+.2f} [{c['lo']:+.2f}, {c['hi']:+.2f}]") + " |",
            row("*Control:* ordinary hits per second", m["hits_per_second"], "{:.1f}".format, ratio),
            row("*Control:* the size of an ordinary hit", m["hit_size"], "{:,.0f}".format, ratio),
            row("*Control:* the same, by the players who did not throw", m["hit_size_others"], "{:,.0f}".format, ratio),
            row("*Control:* share of the ordinary hits made by the throwers", m["thrower_hits"], pct, ratio),
            row("*Control:* ordinary hits that are direct", m["direct"], pct, points),
            row("*Control:* ordinary hits that are critical", m["critical"], pct, points)]
    return "\n".join(rows)


TABLES = {"value": table_value, "value-all-T": lambda: table_value_all("T"), "value-all-S": lambda: table_value_all("S"),
          "value-all-N": lambda: table_value_all("N"), "versions": table_versions, "crit": table_crit,
          "armour": table_armour, "providers": table_providers, "naive": table_naive,
          "order-T": lambda: table_order("T"), "order-S": lambda: table_order("S"),
          "carriers-T": lambda: table_carriers("T"), "roles": table_roles, "knife": table_knife}


# ---- Markdown to HTML (the subset the paper uses) ----

def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", re.sub(r"<[^>]+>|[*`]", "", text).lower()).strip("-")


# A heading that was renamed keeps its old address: a link to the published page's old anchor
# still lands on the section. New id -> the ids it had in earlier versions.
OLD_ANCHORS = {
    "6-what-to-prioritise": ["6-what-to-bring"],
    "6-1-the-order-by-real-world-effect-on-boss-dps": ["6-1-the-order-by-return-and-what-is-known-of-the-investment"],
    "6-2-the-priorities-in-practice": ["6-2-in-practice"],
    "3-7-the-fights-that-had-an-effect-and-what-can-be-seen-of-its-cost": ["3-7-return-and-what-can-be-seen-of-the-investment"],
}
USED_OLD_ANCHORS = set()


def old_anchors(sid):
    USED_OLD_ANCHORS.add(sid)
    return "".join(f'<span id="{old}"></span>' for old in OLD_ANCHORS.get(sid, []))


def inline(s):
    out = []
    for part in re.split(r"(`[^`]+`)", s):
        if len(part) > 2 and part.startswith("`") and part.endswith("`"):
            out.append("<code>" + html.escape(part[1:-1]) + "</code>")
            continue
        t = html.escape(part, quote=False)
        t = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", lambda m: f'<a href="{m.group(2)}">{m.group(1)}</a>', t)
        t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
        t = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", t)
        out.append(t)
    return "".join(out)


def cells_of(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def is_block_start(line):
    return bool(re.match(r"(#{1,4} |```|\||- |\d+\. |> |\[\[figure:|---$)", line))


def md_to_html(md, figure_html):
    lines, out, i, open_section, toc = md.split("\n"), [], 0, False, []
    tables = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if line.startswith("```"):
            j, buf = i + 1, []
            while j < len(lines) and not lines[j].startswith("```"):
                buf.append(lines[j])
                j += 1
            out.append("<pre><code>" + html.escape("\n".join(buf)) + "</code></pre>")
            i = j + 1
            continue
        m = re.match(r"(#{1,4}) (.*)", line)
        if m:
            level, text = len(m.group(1)), m.group(2).strip()
            sid = slug(text)
            if level == 2:
                if open_section:
                    out.append("</section>")
                out.append(f'<section id="{sid}">')
                open_section = True
                toc.append((sid, text))
                out.append(f"<h2>{old_anchors(sid)}{inline(text)}</h2>")
            else:
                out.append(f'<h{level} id="{sid}">{old_anchors(sid)}{inline(text)}</h{level}>')
            i += 1
            continue
        m = re.match(r"\[\[figure:([\w-]+)\|(.*)\]\]\s*$", line)
        if m:
            out.append(figure_html(m.group(1), m.group(2)))
            i += 1
            continue
        if line.startswith("|") and i + 1 < len(lines) and re.match(r"\|[\s:|-]+\|\s*$", lines[i + 1]):
            head, align = cells_of(line), []
            for c in cells_of(lines[i + 1]):
                align.append("right" if c.endswith(":") and not c.startswith(":") else "center" if c.endswith(":") else "")
            j, body = i + 2, []
            while j < len(lines) and lines[j].startswith("|"):
                body.append(cells_of(lines[j]))
                j += 1

            def td(tag, k, text):
                a = align[k] if k < len(align) else ""
                cls = "num" if a == "right" else ("mid" if a == "center" else "")
                body = inline(text)
                if tag == "th" and len(text.split()) >= 4:
                    # A heading that wraps must not leave a two-letter word alone on its last line
                    # ("... in fights that had / it"): the last short word stays with the one before it.
                    # Not in a heading of three words or fewer ("if always up"), which sits over a narrow
                    # column of figures and would only make it wider
                    body = re.sub(r" (\w{1,2})$", " \\1", body)
                # A figure with a long note in brackets after it: the note may drop to a line of its own,
                # so that the table fits the text column instead of running past it
                m = re.match(r"(.+?) (\([^()]{14,}\))$", text) if tag == "td" and cls == "num" else None
                if m:
                    cls = "num long"
                    body = f'<span class="nw">{inline(m.group(1))}</span> <span class="nw">{inline(m.group(2))}</span>'
                attr = f' class="{cls}"' if cls else ""
                return f"<{tag}{attr}>{body}</{tag}>"
            # "ranked": a narrow first column, the label is the second. "wide": eight columns or more, with less
            # room between them, so that the widest table fits the text column on a desktop too
            classes = (["wide"] if len(head) >= 8 else []) + (["ranked"] if head and head[0] == "Rank" else [])
            ranked = f' class="{" ".join(classes)}"' if classes else ""
            # The box scrolls sideways on a narrow screen: a keyboard reaches it only if it can take the focus
            # (Safari gives a scrolling box none by itself), and a box that takes the focus needs a name
            tables += 1
            columns = ", ".join(re.sub(r"<[^>]+>|[*_`]", "", c).strip() for c in head[:3]) + (" and more" if len(head) > 3 else "")
            region = html.escape(f"Table {tables}: {columns}", quote=True)
            t = [f'<div class="table-wrap" tabindex="0" role="region" aria-label="{region}"><table{ranked}><thead><tr>'
                 + "".join(td("th", k, c) for k, c in enumerate(head)) + "</tr></thead><tbody>"]
            for row in body:
                t.append("<tr>" + "".join(td("td", k, c) for k, c in enumerate(row)) + "</tr>")
            t.append("</tbody></table></div>")
            out.append("".join(t))
            i = j
            continue
        m = re.match(r"(- |\d+\. )", line)
        if m:
            ordered = line[0].isdigit()
            items, j = [], i
            while j < len(lines):
                mm = re.match(r"(- |\d+\. )(.*)", lines[j])
                if mm and (lines[j][0].isdigit() == ordered):
                    items.append(mm.group(2))
                elif lines[j].startswith("  ") and lines[j].strip() and items:
                    items[-1] += " " + lines[j].strip()
                else:
                    break
                j += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
            i = j
            continue
        if line.startswith("> "):
            j, buf = i, []
            while j < len(lines) and lines[j].startswith(">"):
                buf.append(lines[j][1:].strip())
                j += 1
            paras = "\n".join(buf).split("\n\n")
            out.append('<blockquote>' + "".join(f"<p>{inline(' '.join(p.split()))}</p>" for p in paras if p.strip()) + "</blockquote>")
            i = j
            continue
        if line.strip() == "---":
            out.append("<hr>")
            i += 1
            continue
        j, buf = i, []
        while j < len(lines) and lines[j].strip() and not (j > i and is_block_start(lines[j])):
            buf.append(lines[j].strip())
            j += 1
        out.append(f"<p>{inline(' '.join(buf))}</p>")
        i = j
    if open_section:
        out.append("</section>")
    return "\n".join(out), toc


VIZ_CSS = "".join(f"svg.viz .{c}{{{prop}:var({var})}}" for c, (prop, var, _val) in STYLE.items())

PAGE_CSS = """
:root{ /* a working paper: one reading column, figures and tables at full sheet width. One family for all of it, the home
  page's and the figures' own: the text quotes the tables' numbers, and Georgia's old-style numerals made them look like others */
  --page:#f4f6f9; --sheet:#ffffff; --ink:#16181d; --ink-2:#596072; --rule:#dde2ea; --accent:#1b64be; --wash:#eef4fc;
  --font-body:"Segoe UI",system-ui,-apple-system,"Helvetica Neue",Arial,sans-serif;
  --font-ui:var(--font-body);
  --font-mono:"Cascadia Mono",Consolas,"SFMono-Regular",Menlo,monospace;
  --viz-surface:#ffffff; --viz-ink:#191919; --viz-ink2:#666666; --viz-grid:#e7e7e7; --viz-axis:#c2c2c2;
  --viz-s1:#257de0; --viz-s1-light:#84b9f3; --viz-s2:#f47230; --viz-context:#9c9c9c;
  color-scheme:light;
}
@media (prefers-color-scheme: dark){
  :root:not([data-theme="light"]){
    --page:#0b0b0b; --sheet:#191919; --ink:#ececec; --ink-2:#a3a8b3; --rule:#33373f; --accent:#6aabf1; --wash:#1d2530;
    --viz-surface:#191919; --viz-ink:#efefef; --viz-ink2:#9c9c9c; --viz-grid:#303030; --viz-axis:#474747;
    --viz-s1:#338ced; --viz-s1-light:#1757ac; --viz-s2:#e76624; --viz-context:#666666;
    color-scheme:dark;
  }
}
:root[data-theme="dark"]{
  --page:#0b0b0b; --sheet:#191919; --ink:#ececec; --ink-2:#a3a8b3; --rule:#33373f; --accent:#6aabf1; --wash:#1d2530;
  --viz-surface:#191919; --viz-ink:#efefef; --viz-ink2:#9c9c9c; --viz-grid:#303030; --viz-axis:#474747;
  --viz-s1:#338ced; --viz-s1-light:#1757ac; --viz-s2:#e76624; --viz-context:#666666;
  color-scheme:dark;
}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--page);color:var(--ink);font-family:var(--font-body);font-size:17px;line-height:1.6}
.sheet{max-width:58rem;margin:0 auto;background:var(--sheet);padding:3.5rem clamp(16px,5vw,4.5rem) 4rem}
header.front{border-bottom:1px solid var(--rule);padding-bottom:1.5rem;margin-bottom:2rem}
.kicker{font-family:var(--font-ui);font-size:.8rem;letter-spacing:.08em;text-transform:uppercase;color:var(--ink-2);margin:0 0 1rem}
h1{font-family:var(--font-ui);font-weight:600;font-size:clamp(1.7rem,4.2vw,2.5rem);line-height:1.15;margin:0 0 .6rem;text-wrap:balance;letter-spacing:-.01em}
.subtitle{font-size:1.2rem;line-height:1.4;color:var(--ink-2);margin:0 0 1.2rem;max-width:40rem;text-wrap:balance}
.byline{font-family:var(--font-ui);font-size:.9rem;color:var(--ink-2);margin:.15rem 0}
.byline strong{color:var(--ink);font-weight:600}
.print-only{display:none}
nav.site{display:flex;align-items:center;gap:.6rem;font-family:var(--font-ui);font-size:.9rem;color:var(--ink-2);margin:-1.5rem 0 2rem}
nav.site a{display:inline-flex;align-items:center;gap:.45rem;color:var(--ink);font-weight:600;text-decoration:none}
nav.site a:hover{text-decoration:underline}
nav.site a.where{font-weight:400;color:var(--ink-2)}
nav.site img{width:22px;height:22px}
nav.toc{font-family:var(--font-ui);font-size:.92rem;margin:0 0 2.5rem}
nav.toc p{margin:0 0 .4rem;color:var(--ink-2);font-size:.8rem;letter-spacing:.08em;text-transform:uppercase}
nav.toc ol{margin:0;padding:0;list-style:none;columns:2;column-gap:2rem}
nav.toc li{margin:.15rem 0;break-inside:avoid}
a{color:var(--accent);text-decoration-thickness:1px;text-underline-offset:2px}
a:focus-visible,.table-wrap:focus-visible,.fig-scroll:focus-visible{outline:2px solid var(--accent);outline-offset:2px;border-radius:2px}
section{margin:0 0 2.6rem}
section > p, section > ul, section > ol, section > blockquote, section > h3, section > h4{max-width:39rem}
h2{font-family:var(--font-ui);font-weight:600;font-size:1.45rem;line-height:1.25;margin:0 0 1rem;padding-top:1.1rem;border-top:1px solid var(--rule);text-wrap:balance}
h3{font-family:var(--font-ui);font-weight:600;font-size:1.1rem;line-height:1.3;margin:1.9rem 0 .5rem;text-wrap:balance}
h4{font-family:var(--font-ui);font-weight:600;font-size:.98rem;margin:1.4rem 0 .4rem}
p{margin:0 0 1rem}
ul,ol{margin:0 0 1rem;padding-left:1.3rem}
li{margin:.3rem 0}
strong{font-weight:600}
code{font-family:var(--font-mono);font-size:.84em;background:var(--wash);padding:.08em .3em;border-radius:3px}
pre{background:var(--wash);padding:.9rem 1rem;border-radius:6px;overflow-x:auto;font-size:.82rem;line-height:1.5;max-width:42rem}
pre code{background:none;padding:0;font-size:inherit}
blockquote{margin:0 0 1.2rem;padding:.9rem 1.1rem;background:var(--wash);border-left:3px solid var(--accent);border-radius:0 6px 6px 0}
blockquote p:last-child{margin-bottom:0}
section#summary{background:var(--wash);border-radius:8px;padding:.4rem 1.5rem 1rem;margin-bottom:2.6rem;max-width:44rem}
section#summary h2{border-top:none}
section#summary > p, section#summary > ul, section#summary > ol{max-width:41rem}
.table-wrap{overflow-x:auto;margin:1.2rem 0 1.5rem}
table{border-collapse:collapse;font-family:var(--font-ui);font-size:.88rem;line-height:1.4;min-width:100%}
th,td{padding:.42rem .6rem;text-align:left;vertical-align:top;border-bottom:1px solid var(--rule)}
th{font-weight:600;color:var(--ink-2);border-bottom:1.5px solid var(--ink-2);vertical-align:bottom}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
td.num{white-space:nowrap}
td.num.long{white-space:normal}
.nw{white-space:nowrap}
th:first-child,td:first-child{min-width:9.5em}
table.wide th,table.wide td{padding-left:.5rem;padding-right:.5rem}
table.ranked th:first-child,table.ranked td:first-child{min-width:0;width:3.4em}
table.ranked th:nth-child(2),table.ranked td:nth-child(2){min-width:9.5em}
table.ranked th,table.ranked td{padding-left:.5rem;padding-right:.5rem}
td.mid,th.mid{text-align:center}
tbody tr:last-child td{border-bottom:1.5px solid var(--ink-2)}
figure{margin:1.6rem 0 1.9rem}
.fig-scroll{overflow-x:auto;border:1px solid var(--rule);border-radius:8px;padding:14px 12px 8px;background:var(--viz-surface)}
svg.viz{display:block;width:100%;min-width:600px;max-width:760px;height:auto;margin:0 auto}
svg.viz text{font-family:var(--font-body)}
svg.viz .num{font-variant-numeric:tabular-nums}
figcaption{font-family:var(--font-ui);font-size:.86rem;line-height:1.45;color:var(--ink-2);margin-top:.6rem;max-width:44rem}
figcaption strong{color:var(--ink)}
hr{border:none;border-top:1px solid var(--rule);margin:2rem 0}
footer{font-family:var(--font-ui);font-size:.8rem;color:var(--ink-2);border-top:1px solid var(--rule);padding-top:1rem;margin-top:3rem}
@media (max-width:920px){ /* a tablet's width: the eight-column tables fit the sheet without scrolling sideways. Print uses these rules too: an A4 page is about 673 px wide inside its margins, and the PDF's page breaks depend on them */
  table{font-size:.76rem} th,td{padding:.4rem .4rem}
  table.wide th,table.wide td{padding-left:.4rem;padding-right:.4rem}
  th:first-child,td:first-child{min-width:8.5em}
  table.ranked th:first-child,table.ranked td:first-child{width:2.6em}
  table.ranked th:nth-child(2),table.ranked td:nth-child(2){min-width:7.5em}
  table.ranked th,table.ranked td{padding-left:.36rem;padding-right:.36rem}
}
@media (max-width:640px){ body{font-size:16px} nav.toc ol{columns:1} .sheet{padding-top:2rem} }
@page{ size:A4; margin:17mm 16mm 18mm; @bottom-center{ content:counter(page); font-family:"Segoe UI",sans-serif; font-size:8.5pt; color:#666 } }
@media print{
  :root{ --page:#fff; --sheet:#fff; --ink:#111; --ink-2:#555; --rule:#d9d9d9; --accent:#1b64be; --wash:#f1f5fb;
    --viz-surface:#fff; --viz-ink:#191919; --viz-ink2:#666; --viz-grid:#e7e7e7; --viz-axis:#c2c2c2;
    --viz-s1:#257de0; --viz-s1-light:#84b9f3; --viz-s2:#f47230; --viz-context:#9c9c9c; color-scheme:light }
  html{font-size:9.6pt} /* the sizes in rem follow the body down, so a caption stays smaller than the text it stands beside */
  body{font-size:10.2pt;line-height:1.48;background:#fff}
  .sheet{max-width:none;padding:0}
  section > p, section > ul, section > ol, section > blockquote, pre, figcaption{max-width:none}
  ol{padding-left:1.8rem} /* a number of two digits: at 1.3rem its first one was cut off at the edge of the page box */
  section#summary > p, section#summary > ul, section#summary > ol, section#summary{max-width:none}
  h2,h3,h4{break-after:avoid}
  figure,tr,blockquote,pre{break-inside:avoid}
  tbody tr:nth-child(-n+2){break-after:avoid} tbody tr:nth-last-child(-n+2){break-before:avoid} /* no row alone on a page */
  footer{margin-top:0;padding-top:.4rem;font-size:7.6pt;line-height:1.4;break-inside:avoid}
  section:last-of-type{margin-bottom:.6rem}
  section:last-of-type .table-wrap:last-child{margin-bottom:.5rem}
  pre{white-space:pre-wrap;overflow:visible}
  .fig-scroll{overflow:visible;border:none;padding:0}
  svg.viz{min-width:0;max-width:158mm}
  .table-wrap{overflow:visible}
  table{font-size:8.6pt}
  th:first-child,td:first-child{min-width:31mm}
  a{color:inherit;text-decoration:none}
  nav.toc{margin-bottom:1.5rem}
  nav.site,.screen-only{display:none}
  .print-only{display:inline}
  *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
}
"""


def main():
    with open(os.path.join(HERE, "paper.src.md"), encoding="utf-8") as fh:
        src = fh.read()
    front, body = src.split("\n---\n", 1)
    meta = dict(line.split(": ", 1) for line in front.strip().splitlines() if ": " in line)
    body = re.sub(r"\{\{([^}]+)\}\}", placeholder, body)

    def table(m):
        if m.group(1) not in TABLES:
            missing.append(m.group(0))
            return m.group(0)
        return TABLES[m.group(1)]()
    body = re.sub(r"^\[\[table:([\w-]+)\]\][ \t]*$", table, body, flags=re.M)

    # figures, numbered in order
    numbers = {}
    for m in re.finditer(r"^\[\[figure:([\w-]+)\|", body, flags=re.M):
        numbers.setdefault(m.group(1), len(numbers) + 1)

    def figure_md(m):
        name, caption = m.group(1), m.group(2)
        return f"![Figure {numbers[name]}](figures/{name}.svg)\n\n**Figure {numbers[name]}.** {caption}"

    def figure_html(name, caption):
        with open(os.path.join(HERE, "figures", name + ".svg"), encoding="utf-8") as fh:
            svg = fh.read().strip()
        svg = re.sub(r"<style>.*?</style>", "", svg, count=1, flags=re.S)
        svg = re.sub(r'(<svg[^>]*?) width="\d+" height="\d+"', r'\1 class="viz"', svg, count=1)
        return (f'<figure id="{name}"><div class="fig-scroll" tabindex="0" role="region" aria-label="Figure {numbers[name]}">{svg}</div>'
                f"<figcaption><strong>Figure {numbers[name]}.</strong> {inline(caption)}</figcaption></figure>")

    # the Markdown edition
    head_md = [f"# {meta['title']}", "", f"**{meta['subtitle']}**", "", f"{meta['byline']}  ", f"{meta['version']}  ", f"*{meta['status']}*  ",
               f"Online: <{meta['online']}> · questions and corrections: <{meta['discuss']}>", ""]
    md = "\n".join(head_md) + re.sub(r"^\[\[figure:([\w-]+)\|(.*)\]\][ \t]*$", figure_md, body, flags=re.M)
    # The blind pass's files are beside the page on the site, not beside this file: the page links to them as they
    # are, and the Markdown edition, read in the repository, by their address (the figures are in this folder).
    md = md.replace("](blind-pass/", f"]({meta['online']}blind-pass/")
    with open(os.path.join(HERE, "paper.md"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(md.rstrip() + "\n")

    # the page
    content, toc = md_to_html(body, figure_html)
    toc_html = "".join(f'<li><a href="#{sid}">{inline(text)}</a></li>' for sid, text in toc)
    bare = lambda url: re.sub(r"^https?://", "", url)  # noqa: E731

    def page(site):
        """The page: for the site (a bar home, a canonical address, link-preview tags) or to stand alone."""
        root = "../" * (meta["slug"].count("/") + 1)
        title = html.escape(meta["title"])
        desc = html.escape(meta["description"], quote=True)
        head, bar = "", ""
        if site:
            here = "{{site_url}}" + meta["slug"] + "/"
            head = f"""<link rel="canonical" href="{here}">
<link rel="icon" type="image/png" href="{root}favicon.png">
<meta property="og:type" content="article">
<meta property="og:site_name" content="ESO Log Tail">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{here}">
<meta property="og:image" content="{{{{site_url}}}}social-card.png">
<meta property="og:image:width" content="1280">
<meta property="og:image:height" content="640">
<meta property="og:image:alt" content="ESO Log Tail: the app's icon and name beside a fight summary with ability bars and buff uptimes">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{{{{site_url}}}}social-card.png">
"""
            bar = (f'<nav class="site" aria-label="Site"><a href="{root}"><img src="{root}favicon.png" alt="" width="22" height="22">'
                   f'ESO Log Tail</a><span aria-hidden="true">›</span><a class="where" href="{root}#research">Research</a></nav>\n')
        pdf = meta["pdf"] if site else "paper.pdf"
        # On the site's page the address comes from the site's build, like the canonical link; the page that
        # stands alone, which the PDF is printed from, has it from the front matter. Both read alike.
        online = "{{site_url}}" + meta["slug"] + "/" if site else meta["online"]
        links = (f'<span class="print-only">Online at {online}. Questions and corrections: {bare(meta["discuss"])}.</span>'
                 f'<span class="screen-only"><a href="{pdf}">Download the PDF</a> · Questions and corrections: '
                 f'<a href="{meta["discuss"]}">issue #{meta["discuss"].rsplit("/", 1)[-1]} on GitHub</a></span>')
        return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} · {html.escape(meta['kicker'])}</title>
<meta name="description" content="{desc}">
{head}<style>{PAGE_CSS}{VIZ_CSS}</style>
</head>
<body>
<main class="sheet">
{bar}<header class="front">
<p class="kicker">{html.escape(meta['kicker'])}</p>
<h1>{inline(meta['title'])}</h1>
<p class="subtitle">{inline(meta['subtitle'])}</p>
<p class="byline"><strong>{inline(meta['byline'])}</strong></p>
<p class="byline">{inline(meta['version'])}</p>
<p class="byline">{inline(meta['status'])}</p>
<p class="byline">{links}</p>
</header>
<nav class="toc" aria-label="Contents"><p>Contents</p><ol>{toc_html}</ol></nav>
{content}
<footer>{inline(meta['footer'])}</footer>
</main>
</body>
</html>
"""
    for name, site in (("paper.html", False), ("paper.site.html", True)):
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(page(site))
    page = page(False)
    words = len(re.findall(r"[A-Za-z][A-Za-z'-]+", re.sub(r"\|.*", "", body)))
    print(f"paper.md {len(md):,} characters; paper.html {len(page):,} characters; about {words:,} words outside tables; {len(numbers)} figures")
    print("an at sign in the text:", "@" in md, "| left-over placeholders:", sorted(set(missing)) + re.findall(r"\{\{[^}]*\}\}|\[\[[^\]]*\]\]", md + page))


if __name__ == "__main__":
    main()
