"""What the game's own texts say each named effect is worth: search the set
and skill texts UESP mined (kept by the esobuild export under
build/esobuild-assets/sources) for 'Major X ... by N'."""
import collections
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.normpath(os.path.join(HERE, "..", "..", "esobuild-assets", "sources"))

NAMES = ["Major Courage", "Minor Courage", "Major Force", "Minor Force", "Major Slayer", "Minor Slayer",
         "Major Berserk", "Minor Berserk", "Major Brutality", "Minor Brutality", "Major Sorcery",
         "Minor Sorcery", "Major Savagery", "Minor Savagery", "Major Prophecy", "Minor Prophecy",
         "Major Breach", "Minor Breach", "Major Vulnerability", "Minor Vulnerability",
         "Major Brittle", "Minor Brittle", "Empower", "Off Balance"]


def strings(node, out):
    if isinstance(node, str):
        if len(node) > 30:
            out.append(node)
    elif isinstance(node, dict):
        for v in node.values():
            strings(v, out)
    elif isinstance(node, list):
        for v in node:
            strings(v, out)


def main():
    texts = []
    for fn in ("skill_tree.json", "set_summary.json", "player_skills.json"):
        p = os.path.join(SRC, fn)
        if not os.path.exists(p):
            continue
        with open(p, encoding="utf-8") as fh:
            strings(json.load(fh), texts)
    print(len(texts), "texts")
    clean = [re.sub(r"\|c[0-9a-fA-F]{6}|\|r", "", t) for t in texts]
    for name in NAMES:
        found = collections.Counter()
        pat = re.compile(re.escape(name) + r"[^.]{0,160}?(?:by|of)\s+([0-9][0-9,.]*%?)", re.I)
        for t in clean:
            for mm in pat.finditer(t):
                found[mm.group(0)[len(name):].strip()[:130]] += 1
        print(f"\n{name}:")
        for txt, n in found.most_common(4):
            print(f"   {n:4d}x  {txt}")
    for phrase in ("Powerful Assault", "Pearlescent Ward", "Lucent Echoes", "Roar of Alkosh", "Elemental Catalyst",
                   "Spell Power Cure", "Master Architect", "War Machine", "Roaring Opportunist", "Saxhleel Champion",
                   "Vestment of Olorime", "Touch of Z'en", "Way of Martial Knowledge", "Tremorscale", "Crimson Oath"):
        for t in clean:
            if phrase in t and len(t) < 900 and ("(5 items)" in t or "(2 items)" in t or "items)" in t):
                i = t.find("(5 items)")
                i = i if i >= 0 else t.find("(2 items)")
                print(f"\n{phrase}: {t[i:i + 420] if i >= 0 else t[:420]}")
                break


if __name__ == "__main__":
    main()
