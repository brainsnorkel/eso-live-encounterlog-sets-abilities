"""The ids the game writes under each followed effect's name, from the scan's
count of EFFECT_CHANGED GAINED lines in combat: how many, the share cast by
the unit on itself, and the share written with castTrackId 0.

Usage: id_census.py"""
import collections
import glob
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
NAMES = ["Major Breach", "Minor Breach", "Major Vulnerability", "Minor Vulnerability", "Major Brittle", "Minor Brittle",
         "Crusher", "Roar of Alkosh", "Major Courage", "Minor Courage", "Powerful Assault", "Pearlescent Ward",
         "Major Slayer", "Minor Slayer", "Major Berserk", "Minor Berserk", "Major Force", "Minor Force", "Lucent Echoes",
         "Fated Fortune", "Major Brutality", "Major Sorcery", "Minor Brutality", "Minor Sorcery",
         "Major Savagery", "Major Prophecy", "Minor Savagery", "Minor Prophecy", "Aggressive Horn",
         "Caster-less buffs (120015 family)", "Aura of Pride", "Resonating Glyphic"]

stat = collections.defaultdict(lambda: [0, 0, 0])
name_of = {}
logs_of = collections.defaultdict(int)
n = 0
for p in sorted(glob.glob(os.path.join(HERE, "data", "*.json"))):
    if os.path.basename(p).startswith("_"):
        continue
    with open(p, encoding="utf-8") as fh:
        m = json.load(fh)
    n += 1
    for name, ids in m["effect_ids"].items():
        for i in ids:
            name_of[str(i)] = name
    for i, (g, s, z) in m["idstat"].items():
        a = stat[i]
        a[0] += g
        a[1] += s
        a[2] += z
        logs_of[i] += g > 0
print(f"{n} logs. GAINED lines in combat by id (ids with 1% or more of their name's lines)\n")
print(f"{'effect':34s} {'id':>7s} {'gained':>9s} {'self-cast':>9s} {'castTrackId 0':>13s} {'logs':>5s}")
for name in NAMES:
    ids = [(stat[i][0], i) for i, nm in name_of.items() if nm == name and stat[i][0] > 0]
    tot = sum(g for g, _ in ids) or 1
    for g, i in sorted(ids, reverse=True):
        if g / tot < 0.01:
            continue
        s, z = stat[i][1], stat[i][2]
        print(f"{name:34s} {i:>7s} {g:9d} {s / g:9.0%} {z / g:13.0%} {logs_of[i]:5d}")
