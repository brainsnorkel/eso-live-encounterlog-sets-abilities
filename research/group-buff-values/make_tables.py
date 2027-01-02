"""The survey's tables as markdown (out/tables.md, and out/tables_N.md: the
same cut at section heads into parts that fit a GitHub comment)."""
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "out")
LIMIT = 60000       # a GitHub comment holds 65,536 characters
TOP = ["Major Breach", "Minor Breach", "Crusher", "Roar of Alkosh", "Crimson Oath's Rive", "Runic Sunder",
       "Tremorscale", "Crystal Weapon", "Major Vulnerability", "Minor Vulnerability", "Major Courage",
       "Minor Courage", "Powerful Assault", "Pearlescent Ward", "Major Slayer", "Major Berserk",
       "Minor Berserk", "Major Force", "Minor Force", "Lucent Echoes", "Minor Brittle", "Major Brittle",
       "Touch of Z'en", "Off Balance", "Fated Fortune", "Major Brutality", "Major Sorcery", "Minor Brutality",
       "Minor Sorcery", "Major Savagery", "Minor Savagery", "Empower", "Sundered", "Burning", "Aura of Pride", "Resonating Glyphic"]
TOP += ["Bright Harbinger", "Calculated Defense", "Exploitation", "Standard of Might", "Shattering Banner",
        "Bloody Knife", "Chilling Knife", "Shattering Knife", "Venomous Knife", "Heat Shock",
        "Traumatic Burns", "Behemoth's Vulnerability"]
KINDS = {"armour": "armour, by what else stood", "crit": "critical damage, by what else stood", "taken": "damage taken, exact",
         "person": "per player and ability", "chance": "critical chance, expected size", "horn": "one measured factor"}
lines = []


def f4(x):
    return "" if pd.isna(x) else f"{x:.4f}"


def pct(x):
    return "" if pd.isna(x) else f"{100 * x:.1f}%"


def code(path):
    with open(os.path.join(OUT, path), encoding="utf-8") as fh:
        return "```\n" + "\n".join(line.rstrip() for line in fh.read().rstrip().splitlines()) + "\n```\n"


def section_of(path, start, stop=None):
    """The lines of a text output from the one starting with 'start' up to the one starting with 'stop'."""
    with open(os.path.join(OUT, path), encoding="utf-8") as fh:
        text = fh.read().splitlines()
    i = next(k for k, line in enumerate(text) if line.startswith(start))
    j = next((k for k, line in enumerate(text) if k > i and stop and line.startswith(stop)), len(text))
    return "```\n" + "\n".join(line.rstrip() for line in text[i:j]).rstrip() + "\n```\n"


e = pd.read_csv(os.path.join(OUT, "effects.csv"))
for group in ("large", "small"):
    lines.append(f"\n#### Factor on a hit, {group} groups ({'5 or more' if group == 'large' else '2 to 4'} members in the fight)\n")
    lines.append("| Effect | Critical hits: median [95%] | pairs | logs | people | gained | faded | no change | Normal hits: median [95%] | pairs |")
    lines.append("|---|---|---:|---:|---:|---|---|---:|---|---:|")
    for name in TOP:
        c = e[(e.effect == name) & (e.group == group) & (e.hits == "critical")]
        n = e[(e.effect == name) & (e.group == group) & (e.hits == "normal")]
        if not len(c) and not len(n):
            continue

        def cell(r):
            if not len(r):
                return "", ""
            r = r.iloc[0]
            iv = f" [{f4(r.lo)}, {f4(r.hi)}]" if not pd.isna(r.lo) else ""
            return f"{f4(r['median'])}{iv}", f"{int(r.n):,}"
        cm, cn = cell(c)
        nm, nn = cell(n)
        r = c.iloc[0] if len(c) else n.iloc[0]
        lines.append(f"| {name} | {cm} | {cn} | {int(r.logs)} | {int(r.people)} | {f4(r.gain)} | {f4(r.fade)} | {pct(r.same)} | {nm} | {nn} |")

pl = e[e.placebo]
lines.append("\n#### Placebos: effects the damage formula should not read (median factor; every one with 40 or more pairs)\n")
lines.append("| Effect | Large, critical | Large, normal | Small, critical | Small, normal |")
lines.append("|---|---|---|---|---|")
for name in sorted(pl.effect.unique()):
    cells = []
    for group in ("large", "small"):
        for hits in ("critical", "normal"):
            r = pl[(pl.effect == name) & (pl.group == group) & (pl.hits == hits)]
            if len(r):
                r = r.iloc[0]
                cells.append(f"{f4(r['median'])} [{f4(r.lo)}, {f4(r.hi)}] ({int(r.n):,})")
            else:
                cells.append("")
    lines.append(f"| {name} | " + " | ".join(cells) + " |")

u = pd.read_csv(os.path.join(OUT, "uplift.csv"))
am = pd.read_csv(os.path.join(OUT, "armour_model.csv")).set_index(["ctx", "scope"])
for ctx, label in (("12 vet trial", "12-player veteran trials"), ("2-4 vet", "2 to 4 players, veteran dungeons and arenas"),
                   ("2-4 normal", "2 to 4 players, normal dungeons")):
    t = u[(u.ctx == ctx) & (u.scope == "boss") & (u.kind != "placebo")].sort_values("realized", ascending=False)
    lines.append(f"\n#### What each effect added to boss damage: {label} ({int(t.fights.max()):,} fights with 30 s or more of boss hits)\n")
    lines.append("| Effect | How valued | Share of boss damage it stood on | Mean factor where it stood | Added, as kept up [95%] | If on every hit | A second estimate |")
    lines.append("|---|---|---:|---:|---|---:|---|")
    key = (ctx, "boss")
    for _, r in t.iterrows():
        if r.realized < 0.0005:
            continue
        second = ""
        if r.kind == "armour" and f"{r.effect}: realized" in am.columns:
            second = f"resistance model {pct(am.loc[key, r.effect + ': realized'])} / {pct(am.loc[key, r.effect + ': full'])}"
        elif r.effect.startswith("("):
            ch = sorted([r.chain_big_first, r.chain_small_first])
            second = (f"this row is the cap model; with 5 more own points {pct(r.model_own5)}; "
                      f"from the measured factors alone {pct(ch[0])} to {pct(ch[1])}")
        elif r.kind == "crit" and not pd.isna(r.model):
            second = f"cap model {pct(r.model)}"
        elif r.kind == "person" and not pd.isna(r.pooled):
            second = f"without the ability step {pct(r.pooled)}"
        elif r.kind == "chance":
            second = f"at the measured points {pct(r.at_measured)}"
        lines.append(f"| {r.effect} | {KINDS.get(r.kind, r.kind)} | {pct(r.reach)} | {f4(r.factor)} | {pct(r.realized)} [{pct(r.lo)}, {pct(r.hi)}] | "
                     f"{'' if r.effect.startswith('(') else pct(r.full)} | {second} |")
    pl_rows = u[(u.ctx == ctx) & (u.scope == "boss") & (u.kind == "placebo")].sort_values("realized", ascending=False)
    if len(pl_rows):
        lines.append(f"\nThe floor: {len(pl_rows)} placebos through the same arithmetic \"added\" up to {100 * pl_rows.realized.max():.2f}% "
                     f"({', '.join(f'{r.effect} {100 * r.realized:.2f}%' for r in pl_rows.head(3).itertuples())}).")
    lines.append(f"\nResistance model, same hits: {pct(am.loc[key, 'at cap'])} of the damage dealt with no resistance left; "
                 f"{am.loc[key, 'mean resistance left']:,.0f} left on the average hit, which cost {pct(am.loc[key, 'damage lost to resistance left'])} of the damage; "
                 f"every armour debuff together added {pct(am.loc[key, 'all armour debuffs: realized'])}.")

lines.append("\n#### Critical damage effects: measured factor on critical hits by the other critical damage points on the hit\n")
lines.append(section_of("uplift.txt", "== critical damage effects", "== how abilities answer"))
lines.append("\n#### How abilities answer each buff on the attacker\n")
lines.append(section_of("uplift.txt", "== how abilities answer"))
for title, path in (("Who a buff on the attacker came from: the player's own cast or someone else's", "provided.txt"),
                    ("Brutality and Sorcery cover for each other", "statpairs.txt"),
                    ("Brutality, Sorcery, Savagery and Prophecy by game version: the share of players' hits with each standing", "sister_by_version.txt"),
                    ("Critical-chance buffs, from the share of hits that are critical", "critrate.txt"),
                    ("Armour debuffs by what else stood on the target: measured against the resistance model", "armour_buckets.txt"),
                    ("The resistance model's fit", "armour_model.txt"),
                    ("The critical multiplier, measured from adjacent critical and normal hits", "critmult.txt"),
                    ("Skeptic's checks: by game version, direct hits and ticks, the naive comparison, people, who applies each effect", "checks.txt"),
                    ("The war horn's resources", "horn.txt"),
                    ("At the hit or at the cast: where an attacker's buff is read", "snapshot.txt"),
                    ("Casts made with a buff against casts made without, hits alike", "cast_groups.txt"),
                    ("Hits inside a same-instant refresh: dealt with the effect or without", "patched_check.txt"),
                    ("The ids under each effect's name", "id_census.txt"),
                    ("Two casters' copies of one effect: time an id-keyed tracker loses", "instances_all.txt")):
    lines.append(f"\n#### {title}\n")
    lines.append(code(path))
text = "\n".join(lines) + "\n"
with open(os.path.join(OUT, "tables.md"), "w", encoding="utf-8") as fh:
    fh.write(text)
# parts that fit a comment, cut at section heads
sections = ("\n" + text).split("\n#### ")
parts, cur = [], ""
for sec in sections[1:]:
    sec = "#### " + sec.rstrip() + "\n\n"
    if cur and len(cur) + len(sec) > LIMIT:
        parts.append(cur)
        cur = ""
    cur += sec
parts.append(cur)
for old in os.listdir(OUT):
    if old.startswith("tables_") and old.endswith(".md"):
        os.remove(os.path.join(OUT, old))
for i, part in enumerate(parts, 1):
    with open(os.path.join(OUT, f"tables_{i}.md"), "w", encoding="utf-8") as fh:
        fh.write(part)
    print(f"tables_{i}.md: {len(part)} characters; has an at sign: {'@' in part}")
print(len(text), "characters in all")
