"""
A player's pools without the ultimates that swell them (engine side, no Qt).

Design: a player's max health, magicka and stamina are the highest values
their own BEGIN_CAST lines carry in the fight, and the role is read from the
largest (``esolog_tail.infer_player_role``): health a tank, at the time of
this note on the pool alone and since issue #315 only with a tank's tool or
armor in the build, so the roles and questions counted below are of the
rule as it was. The pools a row shows are still read this way. Two ultimates
turn the caster into something else for about twenty seconds and raise the
pools while they last. Bone Goliath (Necromancer) adds 30,000 max health by
its tooltip, and Blood Scion (Vampire) 10,000 to each of the three. One cast
made in the form was the fight's highest reading, so a necromancer damage
dealer who used their ultimate read as a tank, and was asked "Is this a
tank?" (``build_issues``, rule tank-in-doubt).

What the logs show (422 split logs of January to December 2026; 24 hold a
cast made in one of the forms, by 86 players-in-a-combat):

- By every cast of the fight, health was the largest pool of 82 of the 86.
  By the casts made outside the form it was the largest of 19: the tanks,
  with 44,000 to 49,000 health outside the form, and a few whose health is
  narrowly over their stamina. The other 63 are led by stamina (60) or
  magicka (3).
- The form is a set of effects on the caster, gained and faded together
  (``GOLIATH_EFFECTS``, ``SCION_EFFECTS``). Each skill's own id is one of
  them, for the whole 22.0 s of a Goliath and 20.1 s of a Scion; a Goliath
  has a 1.2 s "Bone Goliath Transform" beside it and one or two more that
  begin when that ends. Blood Scion itself and Perfect Scion were on no
  player in these logs; their skill ids are listed by the rule the other
  five follow.
- The rise is not the tooltip's. A Goliath's health read 27,000 to 47,500
  over the same player's readings outside it (median 39,600; 37,800, which
  is 30,000 x 1.26, for several tanks), magicka and stamina unmoved. A
  Swarming Scion's three pools read about 10,500 to 13,000 higher each.
  The tooltip's figure is scaled by the player's own percentage bonuses,
  which no line gives.
- The effects bracket the rise. The skill's own id is gained 0 to 1.3 s
  before the first line that shows the higher health, and the last of the
  effects fades at or before the first line that shows it gone. Of 2,799
  casts made within 3 s of one of these effect lines, none carried the
  higher health while no effect was up. The last FADED line itself still
  carries it, in 111 of the 115 form ends a cast follows; the nearest such
  cast is 17 ms on and carries the player's own. No cast shares a last
  FADED's millisecond in the logs.

The rules:

1. A reading on a cast made while one of the effects is up on the caster is
   left out (``in_form``): the pools are the highest values of the other
   casts. A real tank's health still leads, since theirs leads without the
   form too. The millisecond of an effect's FADED is in the form, since
   that line's own state is.
2. A fight whose every reading was left out takes the pools of the player's
   last fight in the zone that read any (``settle``). With no such fight
   there are no pools, as for a player who cast nothing (issue #287): the
   role then comes from the slotted abilities, and nobody is asked whether
   they are a tank. No row of the 422 logs needed this rule; every
   player-in-a-combat had a cast outside the form.

Taking the tooltip's figure off the readings made in the form was the other
way to settle rule 2, and the logs are against it: less 30,000 (and 10,000
a pool for a Scion), the readings in the form name the same largest pool as
the readings outside it in 32 of the 86, against 23 for the readings as
they are.

Replayed over the 422 logs against the code before (9,730 fights, 64,254
rows), 73 rows differ, in 69 fights of 23 logs, and nothing else does. Each
is a row of a player who cast in a form in that log, and only its pools,
role and findings differ. 56 rows read as a tank are damage dealers again,
and 54 of them are no longer asked whether they are a tank. (230 of the
fights are in two splits, none of them one of the 69; with those counted
once, 2,217 rows were asked and 2,163 are.) 15 keep the role: 6 tanks, who
show their own health (44,924 where 82,724 stood), and 9 whose health is
narrowly their largest pool without the form too. 2 rows under a Swarming
Scion were damage dealers before and after. A Goliath's row shows 24,000
to 47,500 less health (median 40,200), a Scion's about 10,000 less in each
pool. The 86 players-in-a-combat make 73 rows: the app joins the combats of
a fight the game cut in two (8 fewer), three players of an overland zone
have no row in any fight (4), and one tank's row is missing for another
reason (issue #279).

A form is taken to have ended ``FORM_CAP_MS`` after the last line of its
effect, whether it faded or not, and at once when the log's clock runs
backwards (a new BEGIN_LOG). Every one of the 384 times a player gained one
of these effects in the logs has its FADED, the longest 30.0 s after. The
cap is for the member the game lets go of in the middle of a fight, whose
effects it does not always write the end of (issue #279): without it
everything they cast afterwards in the zone would be left out.

Not covered: a form already up when the log begins. The game writes no
GAINED for it, so the casts made under it are read as any other. Seen once,
a FADED 9 s into a log from a player who had cast nothing. Nor anything
else that raises a pool for a while (Aggressive Horn, werewolf form, a set
or a synergy): these two ultimates are the ones that turned damage dealers
into tanks.
"""

# Bone Goliath Transformation and its morphs, Pummeling Goliath and Ravenous
# Goliath: each skill's own id (22.0 s), the transform beside it (1.2 s) and
# the effects that follow the transform (20.8 s)
GOLIATH_EFFECTS = frozenset({
    "115001", "115257",             # Bone Goliath Transformation, Bone Goliath
    "118664", "118672", "122691",   # Pummeling Goliath
    "118279", "118288", "118290",   # Ravenous Goliath
    "118802",                       # Bone Goliath Transform
})

# Blood Scion and its morphs: the skill's own id (20.1 s for Swarming Scion,
# the one of the three seen on a player)
SCION_EFFECTS = frozenset({"32624", "38931", "38932"})   # Blood, Perfect, Swarming

# Every effect a reading is left out under, for a cheap test before a call
FORM_EFFECTS = GOLIATH_EFFECTS | SCION_EFFECTS

# How long after an effect's last line its form is still taken to be up: the
# longest span in the logs is 30.0 s, the usual ones 20 to 22 s
FORM_CAP_MS = 40_000

# The key the log time of a player's last FADED of these effects is kept
# under, beside the effects that are up
FADED_AT = "faded"

NO_POOLS = (0, 0, 0)


def note_effect(forms: dict[str, int], change: str, ability_id: str, now: int) -> None:
    """Keep *forms*, a player's form effects that are up (effect id -> the
    log time of its last line), in step with an EFFECT_CHANGED line of one
    of FORM_EFFECTS on them: gone at FADED, whose time is kept under
    FADED_AT, and up from any other change (the game writes GAINED, then
    UPDATED for the skill's own id)."""
    if change == "FADED":
        forms.pop(ability_id, None)
        forms[FADED_AT] = now
    else:
        forms[ability_id] = now


def in_form(forms: dict[str, int], now: int) -> bool:
    """Whether a reading at the log time *now* is one made in a form: one
    of *forms* is up, or one faded this very millisecond. An effect whose
    last line is more than FORM_CAP_MS old, or later than *now* (the clock
    began again), is forgotten here, and so is a fade of an earlier
    millisecond."""
    for key in [k for k, since in forms.items()
                if not 0 <= now - since <= (0 if k == FADED_AT else FORM_CAP_MS)]:
        del forms[key]
    return bool(forms)


def settle(read: tuple[int, int, int], left_out: bool,
           last: tuple[int, int, int]) -> tuple[int, int, int]:
    """The pools (health, magicka, stamina) a fight's row shows and its role
    is read from: *read*, the highest values of the readings made outside a
    form; when there are none and a reading was *left_out*, *last*, the
    pools of the player's last fight in the zone (NO_POOLS when none)."""
    if any(read) or not left_out:
        return read
    return last
