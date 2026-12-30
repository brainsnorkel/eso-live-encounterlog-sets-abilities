"""
Possible group issues: what a large group's fight says the group went
without, or doubled, shown behind an (i) after the fight's title in the
fight pane and counted in the fight list's mark (engine side, no Qt).

Asked for by the maintainer on 2026-12-06: an (i) for large groups with
the things not present that would be expected, naming six: no Major
Courage, a From the Brink slotted twice and who holds it, Enlivening
Overflow slotted twice and who holds it, no Major Breach, no Infused
Crusher, and more than two tanks (three being the norm in veteran
Cloudrest). A player's (i) (build_issues) says what one build lacks; this
one says what the group as a whole lacked, which no player's row can say.

Measured by replaying the 423 split logs of 12 January to 6 December 2026
through the engine (9,522 fights once 231 duplicates are dropped). Of the
3,946 fights with five or more of the logging player's group in them,
3,755 were veteran trials, 128 normal trials and 63 other content: Night
Market and Opulent Ordeal, twelve-player content of no difficulty whose
usual group is not known (Opulent Ordeal had three tanks in all nine of
its fights), and four-player dungeons where a member was replaced
mid-run. In normal trials the group's kit was often simply not brought
(no Major Courage in 25 to 74% of the fights by length, no Crusher in 21
to 74%), so a finding there would be a permanent note on every pick-up
group, as the Minor Slayer rule found for normal difficulty (build_issues).
So the rules judge a large group (effect_rules.group_size_class) in a
veteran trial (TRIAL_ZONE_IDS) only.

What the group put up is judged in boss fights of GROUP_MIN_S or more and
not against the Trial dummy, which keeps a trial group's debuffs and
buffs on itself (pen_crit): a trash pull is often over before the kit is
up (no Major Breach in 21% of veteran trial trash fights under 10 s, 0.7%
of boss fights over a minute), and the floor is the tank Breach rule's.
That leaves 1,208 boss fights, in which:

- **No Major Courage on the group** (89 fights, 24 logs). Major Courage
  adds 430 Weapon and Spell Damage; Spell Power Cure and Vestment of
  Olorime give it in a trial. A span of the buff's own id on a member of
  the group clears it, the id the uptime strip's default row follows
  (MAJOR_COURAGE_IDS), so this finding and the strip's red 0% row agree.
  The game names six ids Major Courage. 109966 is the buff's own, written
  whatever gives it; a set's buff is written again under the set's own id
  (Spell Power Cure's 66902, and 109994, 137295 and 172867), which in the
  423 logs was never up without 109966 (set_text says the same of the
  sets). 120015, which the game's text gives a fixed 258, comes with no
  caster, refreshed each second on one or two players through whole trial
  fights, so it is no healer's buff to the group: counted on the strip it
  lifted 80 fights' rows to about 100% (a Dreadsail Reef fight's 18%
  among them) and cleared one red 0% row of 428, so neither the strip nor
  this rule counts it. The fights without it cluster by group, not by
  boss: one Hel Ra Citadel run had none in all 11 of its boss fights, a
  Sanity's Edge run in all 8.
- **No Major Breach on the enemies** (11 fights, 7 logs): any span on any
  hostile, whoever applied it, clears it. A tank's own rule
  (build_issues, no-tank-breach) asks the narrower question of the tanks.
- **No Crusher on the enemies** (125 fights, 16 logs; two Halls of
  Fabrication runs had none in all 39 and all 30 of their boss fights),
  and **Crusher, but not from an Infused weapon** (21 fights, 6 logs):
  Crusher was on the enemies, and every player who applied it carries
  their Crushing glyphs on weapons of another trait (pen_crit.
  crusher_weapons: Defending and Charged ice staves, a Defending dagger, a
  healer's Powered restoration staff), so the debuff took 1,622 off the
  target where an Infused glyph takes 2,108. Each caster is judged by
  their strongest glyph's value (CRUSHER_INFUSED_VALUE), not its trait
  alone: five pieces of Torug's Pact lift a glyph of another trait to
  2,351, past an Infused one (no caster in the logs wore it). Under
  Oakensoul Ring it is the strongest on the bar in use, once a cast has
  told which that is (issue #585). A caster
  whose gear shows no Crushing glyph (2 fights), or Crusher from no named
  source or from a unit outside the group's rows, whose glyph is not read
  (33 fights; none of them would otherwise have the finding), leaves the
  question open and
  nothing is said.
  Who applied it and with what is named. A tank's own Crusher, which
  weapon it sits on and whether another player covers it, is issue #317's
  rule on the tank; when every player who applied it is a tank of the
  group with one of its findings (TANK_CRUSHER_RULES), the not-Infused
  finding stays quiet, since each one's (i) already says to carry it
  Infused on the staff (the maintainer's decisions of 6 December 2026).
  He first had it quiet beside any tank's finding, then only when it
  names no one else, so that Crusher from another player is still named:
  that showed it again in 6 fights, a veteran Sunspire Lokkestiiz fight
  whose only caster was a damage dealer with a Precise maul, beside a
  tank with no Crusher on the staff, and 5 veteran Kyne's Aegis fights of
  one group, where a damage dealer's Defending lightning staff brought it
  as well as a flagged tank's. 30 more fights would have said it beside
  the tanks'. The tank rules run first and put their findings on the
  rows, which tank_says_crusher reads.

Who the group is and what it slots is judged in every fight, since it
does not change from pull to pull:

- **A Champion Point star slotted twice** (1,734 fights in 112 logs:
  Enlivening Overflow in 1,255, From the Brink in 803; three holders in 67
  of those findings). Both
  stars' per-player cooldown is shared by every holder (build_issues,
  issue #172: of 282,366 Enlivening Overflow procs, 2 landed while another
  holder's cooldown stood), so a second holder adds little. The holders
  are named with their procs in the fight. The player rule of issue #172
  stays: it flags the holder whose procs over the session fell well short
  of an even share, which is the copy to change.
- **More tanks than the trial takes** (49 fights, 6 logs): a tank is the
  role 'T' and a taunt this session or this fight, as in the tank Breach
  rule. Two is the usual, three in veteran Cloudrest, whose groups ran
  three in 38 of 82 fights and two in 40. The third tanks found taunted
  with Pierce Armor, Inner Rage, Runic Sunder or the Tormentor set, in
  Kyne's Aegis, Lucent Citadel, Sanity's Edge and Dreadsail Reef.

With these gates 1,876 of the 3,755 veteran trial fights carry a group
finding, 1,626 of them a doubled star alone; 1,647 of the 1,876 had a
player's finding already, so the fight list marks 229 fights it did not
(counted with issue #315's tank reading, which took many players' "Is
this a tank?" away).

When the group fights on after END_COMBAT (waiting_hits), the findings
stay as END_COMBAT judged them, as a player's build findings do (the
maintainer's decision 6 there), and the procs named are counted over the
fight's own time. Replaying 85 of the logs with the rebuild's findings
taken instead changed no finding in 2,224 fights, only the procs named in
5 (a Hel Ra Citadel Yokeda Kai kill's 53 to 85, over a long mop-up).
The (i) and its popup name players by unit id ('who'), and the fight pane
draws the names, so the Hide names mask covers them. What the group put
up comes from the pen/crit tracker's fixed rules (Major Courage added to
them for this), never from the uptime line's rules, which the reader can
edit away.
"""

from collections.abc import Iterable
from typing import NamedTuple

from build_issues import STARS
from effect_rules import group_size_class
from pen_crit import CRUSHER_INFUSED_VALUE

# Major Courage's own id, written whatever gives the buff: the one the uptime
# strip's default row follows (effect_rules.UPTIME_LINE_RULES; a test keeps
# them equal). The other ids the game names Major Courage are a set's second
# copy of it or no healer's (see the module notes)
MAJOR_COURAGE = "Major Courage"
MAJOR_COURAGE_IDS = frozenset({"109966"})
CLOUDREST_ZONE_ID = "1051"
# The trials, by the zone id ZONE_CHANGED gives (the names as the logs
# write them): the twelve-player content whose usual group the rules know
TRIAL_ZONE_IDS = {
    "636": "Hel Ra Citadel", "638": "Aetherian Archive", "639": "Sanctum Ophidia",
    "725": "Maw of Lorkhaj", "975": "Halls of Fabrication", "1000": "Asylum Sanctorium",
    CLOUDREST_ZONE_ID: "Cloudrest", "1121": "Sunspire", "1196": "Kyne's Aegis",
    "1263": "Rockgrove", "1344": "Dreadsail Reef", "1427": "Sanity's Edge",
    "1478": "Lucent Citadel", "1548": "Ossein Cage",
}
GROUP_MIN_S = 30.0  # a boss fight long enough for the group to have put up what it brings
# A caster's strongest glyph below pen_crit.CRUSHER_INFUSED_VALUE (2,108, a
# gold Glyph of Crushing on an Infused weapon) is not the Crusher a group expects
# A tank's own Crusher findings (build_issues.tank_crusher_findings, issue
# #317): no Crusher on their ice staff, Crusher on it but not Infused, or
# Crusher on another weapon. Each tells the tank to carry it Infused on the
# staff, so the group's not-Infused finding stays quiet when it would name
# only tanks with one
TANK_CRUSHER_RULES = frozenset({"tank-crusher", "tank-crusher-weapon"})
TANKS_USUAL = 2
# Veteran Cloudrest's three mini-bosses take a tank each
TANKS_USUAL_VETERAN = {CLOUDREST_ZONE_ID: 3}
GROUP_KEY = "group"  # the group's (i) where a player's carries their unit id
GROUP_ISSUES_TITLE = "Possible group issues"

_COUNT_WORDS = {2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six"}


class GroupMember(NamedTuple):
    """One player row of a fight, as the group rules read it."""
    key: str  # the row's unit id, which names the player in a finding
    tank: bool  # the role 'T' and a taunt this session or this fight
    stars: dict  # each Champion Point star slotted (build_issues.STARS) -> procs this fight
    # Crusher applied to a hostile this fight: what the player's strongest
    # Crushing glyph takes off (pen_crit.crusher_weapons: 1,622 gold, 2,108
    # on an Infused weapon, 2,351 or more with Torug's Pact); None when they
    # did not apply it or their gear shows no Crushing glyph to read
    crusher_value: int | None = None
    crusher_applied: bool = False
    crusher_from: str = ""  # their strongest Crushing glyph ('Precise Ice Staff (front bar)')
    # Their row carries a tank's own Crusher finding (TANK_CRUSHER_RULES)
    crusher_said: bool = False


class GroupFight(NamedTuple):
    """What the group rules read of one fight."""
    members: int  # the logging player's group in the fight
    duration_s: float
    zone_id: str
    veteran: bool
    boss: bool  # the group damaged a boss
    kept_by_target: bool  # the Trial dummy, which keeps a group's debuffs on itself
    courage: bool  # Major Courage on a member of the group at any time
    breach: bool  # Major Breach on a hostile at any time, whoever applied it
    crusher: bool  # Crusher on a hostile at any time, whoever applied it
    rows: tuple  # GroupMember for each player row
    # Some of that Crusher came from a source no row stands for: none named,
    # or a unit outside the group's rows, whose glyph cannot be read
    crusher_unread: bool = False


COURAGE_TITLE = "No Major Courage on the group"
COURAGE_DETAIL = (
    "Major Courage adds 430 Weapon and Spell Damage to everyone it reaches, and in a large "
    "group a healer usually keeps it up: Spell Power Cure gives it to a player they "
    "overheal, Vestment of Olorime to the group in a circle a ground skill leaves. Nobody "
    "in the group had it at any time in this fight.")
BREACH_TITLE = "No Major Breach on the enemies"
BREACH_DETAIL = (
    "Major Breach takes 5,948 off the target's Physical and Spell Resistance, for "
    "everyone's damage, and in a large group a tank usually keeps it up, with Pierce Armor, "
    "Ransack, Razor Caltrops or Elemental Susceptibility on a bar. Nobody in the group "
    "applied it to the enemies in this fight.")
CRUSHER_TITLE = "No Crusher on the enemies"
CRUSHER_DETAIL = (
    "Crusher, from a Glyph of Crushing on a weapon, takes 2,108 off the target's Physical "
    "and Spell Resistance from an Infused weapon and 1,622 from any other, for everyone's "
    "damage, and in a large group a tank usually carries it on an Infused ice staff or "
    "one-hand weapon. Nobody in the group applied it in this fight.")
CRUSHER_UNINFUSED_TITLE = "Crusher, but not from an Infused weapon"
CRUSHER_UNINFUSED_DETAIL = (
    "Crusher takes 2,108 off the target's Physical and Spell Resistance from a Glyph of "
    "Crushing on an Infused weapon, whose trait raises the glyph's effect by 30%, and "
    "1,622 from any other. In this fight Crusher came only from weapons that are not "
    "Infused, with no Torug's Pact to make up for it, so the group's penetration was 486 "
    "short while it was up.")
STAR_TITLE = "{count} players slot {star}"
STAR_DETAIL = (
    "{star} {does}, once every {cooldown} seconds per player, and that cooldown is shared "
    "by everyone who slots the star: once any holder's has procced on a player, no "
    "holder's can for {cooldown} seconds. So a group gets little from a second holder; "
    "all but one of them would do more with another star.")
TANKS_TITLE = "{count} tanks in the group"
TANKS_DETAIL = (
    "A large group usually runs {usual}. These {count} players tanked in this fight "
    "(health their largest pool, and a taunt this session or this fight), and every tank "
    "past {limit} is a damage dealer or healer the group goes without.")
TANKS_USUAL_TEXT = "two tanks"
TANKS_USUAL_CLOUDREST = "two tanks, and three in veteran Cloudrest, one for each mini-boss"


def _finding(rule: str, title: str, detail: str, who: Iterable = (), who_label: str = "",
             star=None) -> dict:
    """One group finding: the rule's id, what was found, the rule behind
    it, and who it names: [[unit id, note], ...], the note '' or a few
    words ('4 procs'), under *who_label* ('Slotted by'). The names are the
    fight pane's to draw, under the Hide names mask. A finding about a
    Champion Point star carries 'star' and 'star_url', as a player's does
    (build_issues)."""
    finding = {"rule": rule, "title": title, "detail": detail,
               "who": [[str(key), str(note)] for key, note in who], "who_label": who_label}
    if star is not None:
        finding.update(star=star.name, star_url=star.url)
    return finding


def _count_word(count: int) -> str:
    return _COUNT_WORDS.get(count, str(count))


def _procs_text(count: int) -> str:
    return f"{count} proc" if count == 1 else f"{count} procs"


def tank_says_crusher(player_row: dict) -> bool:
    """The player row carries a tank's own Crusher finding
    (TANK_CRUSHER_RULES) among its build issues."""
    return any(finding.get("rule") in TANK_CRUSHER_RULES
               for finding in player_row.get("build_issues") or ())


def tanks_usual(zone_id) -> int:
    """How many tanks a large group runs in the veteran trial: two, three
    in Cloudrest."""
    return TANKS_USUAL_VETERAN.get(str(zone_id), TANKS_USUAL)


def group_findings(fight: GroupFight) -> list[dict]:
    """The fight's possible group issues (see the module notes): judged in
    a large group's veteran trial fights; what the group put on itself and
    on the enemies in a boss fight of GROUP_MIN_S or more, its Champion
    Point stars and tanks in every fight. [] when not judged or nothing
    was found."""
    if (group_size_class(fight.members or 0) != "large" or not fight.veteran
            or str(fight.zone_id) not in TRIAL_ZONE_IDS):
        return []
    rows = list(fight.rows or ())
    findings = []
    long_enough = (fight.boss and float(fight.duration_s or 0) >= GROUP_MIN_S
                   and not fight.kept_by_target)
    if long_enough and not fight.courage:
        findings.append(_finding("group-no-courage", COURAGE_TITLE, COURAGE_DETAIL))
    if long_enough and not fight.breach:
        findings.append(_finding("group-no-breach", BREACH_TITLE, BREACH_DETAIL))
    if long_enough:
        casters = [row for row in rows if row.crusher_applied]
        if not fight.crusher:
            findings.append(_finding("group-no-crusher", CRUSHER_TITLE, CRUSHER_DETAIL))
        elif (casters and not fight.crusher_unread
              and not all(row.crusher_said for row in casters)
              and all(row.crusher_value is not None and row.crusher_value < CRUSHER_INFUSED_VALUE
                      for row in casters)):
            findings.append(_finding(
                "group-crusher-not-infused", CRUSHER_UNINFUSED_TITLE, CRUSHER_UNINFUSED_DETAIL,
                [(row.key, row.crusher_from) for row in casters], "Applied by"))
    for star in STARS:
        holders = [row for row in rows if star.name in (row.stars or {})]
        if len(holders) >= 2:
            findings.append(_finding(
                "group-second-star",
                STAR_TITLE.format(count=_count_word(len(holders)), star=star.name),
                STAR_DETAIL.format(star=star.name, does=star.does, cooldown=star.cooldown_s),
                [(row.key, _procs_text(int(row.stars.get(star.name) or 0)) + " this fight")
                 for row in holders], "Slotted by", star=star))
    limit = tanks_usual(fight.zone_id)
    tanks = [row for row in rows if row.tank]
    if len(tanks) > limit:
        usual = TANKS_USUAL_CLOUDREST if limit != TANKS_USUAL else TANKS_USUAL_TEXT
        findings.append(_finding(
            "group-tanks", TANKS_TITLE.format(count=_count_word(len(tanks))),
            TANKS_DETAIL.format(usual=usual, count=len(tanks), limit=limit),
            [(row.key, "") for row in tanks], "Tanking:"))
    return findings
