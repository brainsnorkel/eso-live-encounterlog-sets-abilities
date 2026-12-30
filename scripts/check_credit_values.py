#!/usr/bin/env python3
"""
Hold the values of credited DPS (src/credit_table.py, issue #576) against
the game's own texts, after a patch has been taken in.

    python scripts/check_credit_values.py

A buff that kept its id and changed its value is the one change that
nothing else notices: check_data_staleness.py looks for ids, and once the
data is refreshed the app's amber line is gone. So run this after
generate_set_offense.py, which brings every set's bonus text of the new
version to data/sets/bonuses_en.json. No network, no logs, under a second.
The unit tests run it too.

It prints each effect with a number in those texts that is not the one the
table was made for, and exits 1 when there is one. Then change the number
in EFFECTS, and measure the factor again if the effect has one: a factor
belongs to the number it was measured under. A buff's number is the one
most of the sets that name it give, since a text can name two buffs.

The second list is what no text here gives: read those tooltips in the
game, or on ESO-Hub. The effects without a number of the game's are
listed there as well; only new logs can tell whether they changed.
"""

import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from credit_table import BY_HAND, EFFECTS, NAMED, PARTS

TEXTS = ROOT / "data" / "sets" / "bonuses_en.json"
# '430', '20%', or a set's range from its lowest quality to its highest, '7-307'
_NUMBER = r"(?:\d[\d,]*-)?(\d[\d,]*)"


def _texts_of(entry: dict) -> str:
    return " ".join(str(bonus.get("text") or "") for bonus in entry.get("bonuses") or ())


def _numbers(name: str, texts: dict) -> Counter:
    """The numbers the sets' texts give for the buff *name*, by how many do."""
    named = re.compile(re.escape(name) + r"\b[^.]*?\bby " + _NUMBER + r"|" + re.escape(name)
                       + r"\b[^.]*?\btake " + _NUMBER)
    found: Counter = Counter()
    for entry in texts.values():
        for match in named.finditer(_texts_of(entry)):
            found[float((match.group(1) or match.group(2)).replace(",", ""))] += 1
    return found


def wrong(texts: dict | None = None, effects=EFFECTS) -> list[str]:
    """A line for each effect whose number the texts no longer give."""
    if texts is None:
        texts = json.loads(TEXTS.read_text(encoding="utf-8"))["sets"]
    out = []
    for effect in effects:
        if effect.where == BY_HAND:
            continue
        if effect.where == NAMED:
            found = _numbers(effect.name, texts)
            if not found:
                out.append(f"{effect.name}: no set's text gives its number any more, {effect.says:g} in use")
            elif found.most_common(1)[0][0] != effect.says:
                out.append(f"{effect.name}: {found.most_common(1)[0][0]:g} in the sets' texts, {effect.says:g} in use")
            continue
        text = _texts_of(texts.get(effect.where) or {})
        numbers = {float(number.replace(",", "")) for number in re.findall(_NUMBER, text)}
        if effect.says not in numbers:
            out.append(f"{effect.name}: {effect.says:g} is not in the text of set {effect.where} any more")
    return out


def by_hand(effects=EFFECTS) -> list[str]:
    """A line for each effect whose number no text here gives."""
    return [f"{effect.name}: " + (f"{effect.says:g} in use ({PARTS[effect.part]})" if effect.says is not None
                                  else "no number known, measured only")
            for effect in effects if effect.where == BY_HAND]


def main() -> int:
    changed = wrong()
    print("Changed in the game's texts:" if changed else "The game's texts give every value they hold.")
    for line in changed:
        print("  " + line)
    print("Not in any text here, to be read in the game:")
    for line in by_hand():
        print("  " + line)
    return 1 if changed else 0


if __name__ == "__main__":
    sys.exit(main())
