"""
Fight history data structures shared by the engine and frontends.

FightHistoryEntry is the per-fight summary contract: everything a frontend
needs to render a completed fight. FightHistory is the session-scoped,
cursor-navigable collection of those summaries.
"""


class FightHistoryEntry:
    """Compact summary of a completed fight for frontend display."""
    __slots__ = ['timestamp', 'zone_name', 'is_vet', 'duration_s', 'group_dps',
                 'group_boss_dps', 'deaths', 'players', 'buff_summary', 'opener', 'monster_first',
                 'trial_result', 'ended_at', 'boss_name', 'buff_timeline',
                 'death_recaps', 'tracked', 'dps_time_s', 'boss_dps_time_s',
                 'damage_series', 'pen_crit', 'player_names', 'misfortunes',
                 'zone_id', 'difficulty', 'pull', 'time_dead', 'banner_path', 'game_version',
                 'session_stamp', 'locator', 'events', 'casts', 'healing', 'group_issues']

    def __init__(self):
        self.timestamp = ""
        self.ended_at = 0.0  # time.time() when fight ended, for elapsed timer
        self.zone_name = ""
        # The zone's id and difficulty (VETERAN, NORMAL or NONE) from
        # ZONE_CHANGED: the fight list groups fights by them (gui.fight_list)
        self.zone_id = ""
        self.difficulty = ""
        self.is_vet = False
        # The fight time: BEGIN_COMBAT to END_COMBAT
        self.duration_s = 0.0
        # The spans the dps figures divide by (damage_stats): first hit of
        # the group to its last, and the same for the hits on the bosses
        self.dps_time_s = 0.0
        self.boss_dps_time_s = 0.0
        # The group's damage per second of the fight for the DPS graph
        # (damage_stats.FightDamage.series): {'all', 'boss', 'window',
        # 'boss_window'}; None on an entry built without it
        self.damage_series = None
        self.group_dps = 0.0
        # The group's dps against the units the game flags as bosses (0 in
        # a fight without one); each player's share is their 'boss_dps'
        self.group_boss_dps = 0.0
        self.deaths = 0
        # dicts with keys: role, name, class_abbr, dps, boss_dps, dmg_pct, boss_pct (the player's
        # share of the group's damage, and of its damage to the bosses), damage (the damage
        # window's data, see damage_stats.PlayerDamage.snapshot), h, m, s, unit_id, sets,
        # skill_lines, front_bar, back_bar,
        # front_bar_slots, back_bar_slots (a slot the player taunted with carries 'taunt': True),
        # taunts (the abilities they taunted with, see ESOLogAnalyzer._taunts_of),
        # build_issues (the possible build issues behind the row's (i), see build_issues),
        # and for the build window: character, race, gear, mundus, food (see player_build.build_fields)
        self.players = []
        # Every player unit of the fight, rows or not: one dict per player
        # with name (the display name), character and is_local. The Hide
        # names mask (gui.name_mask) reads it, since a player whose build
        # never reached the log has no row above but still casts, heals
        # and dies in the fight's other data
        self.player_names = []
        self.buff_summary = ""
        # Who opened the fight and with what (fight_opener.opener_records):
        # kind ('hit' or 'taunt'), unit_id (the row the act is the player's
        # on), via ('player', 'pet' or 'companion'), owner_id, name (the
        # player's display name, the owner's for a pet or companion), pet,
        # ability, ability_id, skill and skill_id (the pressed skill, when
        # its name differs), target, target_id, time_ms (from BEGIN_COMBAT,
        # negative before it) and edge (at the memory's edge: nobody can be
        # called first). None when nobody hit or taunted an enemy
        self.opener = None
        # A monster's act on a player-side unit before any hit or taunt:
        # unit_id, name, action, action_id, target_kind ('player', 'pet' or
        # 'companion'), target_id (the player's or owner's record id),
        # target_row, target_name, target_pet, in_flight (a player's cast at
        # a living enemy already begun: the actor's fields as above with
        # skill and skill_id, or None), time_ms and edge. None otherwise
        self.monster_first = None
        # The run's result when this fight completed a trial or an arena:
        # trial_id, name, is_vet, duration_ms, score, vitality, vitality_max
        # (see trial_result.from_end_trial); None for any other fight
        self.trial_result = None
        # The run's score banner saved from the screen (banner_capture,
        # issue #167): a Path, set by the GUI when captured or found
        self.banner_path = None
        self.boss_name = ""
        # EXPERIMENTAL: {'duration_ms', 'effects': {name: [interval, ...]}}
        # or None when the buff-timeline experiment is off (the default)
        self.buff_timeline = None
        # One dict per player death, in order (len == deaths): unit_id, name,
        # time_ms (into the fight), killer, ability, ability_id, icon,
        # max_health, events: the last seconds before the death, oldest
        # first (see death_recap.py for the row keys), and casts: the
        # player's own casts in those seconds, oldest first, each with
        # offset_ms, ability_id, ability, icon and extra (the kind of an
        # extra, '' for a skill; issue #214, ESOLogAnalyzer._recap_casts;
        # missing on an entry built before them)
        self.death_recaps = []
        # The tracked effects for this fight (every item of the uptime line
        # is one), one dict per rule in rule order: name, scope, kind, units
        # (what it measured: the scope, or 'mobs' in a fight without a boss),
        # uptime_pct, avg_stacks, max_stacks, mobs_reached, mobs, text (the
        # uptime line's item) and intervals (see
        # effect_rules.EffectTracker.snapshot); [] when there are no rules
        self.tracked = []
        # The group-provided penetration and critical damage of the fight
        # (pen_crit.fight_fields): the cap, the debuffs on the bosses with
        # uptime and casters, and the damage-weighted histograms; each
        # player's own part is their 'pen_crit' dict. None on an entry built
        # without it
        self.pen_crit = None
        # A solo dungeon run's Misfortunes, [name, text] each, as the logging
        # player carried them (misfortunes.py); [] for a run without any,
        # None outside a solo dungeon and on an entry built without them
        self.misfortunes = None
        # Kill or wipe (pull_outcome.pull_record): boss, bosses, outcome
        # ('kill', 'wipe', 'left' or 'unseen'), health_start and
        # health_left (the boss's %, None when no line carried it),
        # health ({boss: [start, left]}), boss_died, players, dead_at_end
        # (record ids), out_at_end (those of them up again by their own
        # revive, issue #223), local_dead_at_end, start_s and end_s (Unix
        # seconds, None without the log's start), zone and continues (it
        # carries on the last pull). None in a fight without a named boss
        # the players damaged
        self.pull = None
        # Each player's time dead in the fight: unit id -> milliseconds,
        # for a player who was down at some point (pull_outcome.TimeDead)
        self.time_dead = {}
        # The game version that wrote the fight's session ('eso.live.12.1',
        # BEGIN_LOG), for the fight history (fight_index); '' when unknown
        self.game_version = ""
        # The session's BEGIN_LOG time as the splitter names the session's
        # file ('261104200512', split_retention.session_stamp), by which the
        # Instance tab finds the fight's split (session_splits, issue #194);
        # '' when no BEGIN_LOG was seen
        self.session_stamp = ""
        # Where the fight's lines are in its log and who its units are, for
        # a view that re-reads the fight from disk (fight_locator, issue
        # #214): a FightLocator, immutable, replaced whole when a fight the
        # game cut in two goes on; None on an entry built without it
        self.locator = None
        # The fight's notable events for the Events tab: the bosses' casts
        # and health, the big hits on the group, the taunts, resurrections
        # and phases (fight_events.FightEvents, immutable, issue #214); None
        # on an entry built without them
        self.events = None
        # Every group player's casts, for the Events tab's actions: when,
        # what, at whom and for how long (fight_casts.FightCasts,
        # immutable, issue #214); None on an entry built without them
        self.casts = None
        # The fight's heals and damage shield absorbs on its players by
        # where they came from, for the Healing tab: the totals, one row for
        # each player or companion that gave any, the sources with no row,
        # and the abilities (healing_sources.summary); None on an entry
        # built without it
        self.healing = None
        # What a large group's fight went without or doubled, behind the
        # (i) after the fight's title: one dict per finding with rule,
        # title, detail and who ([[unit id, note], ...]), see group_issues;
        # [] for a fight without any
        self.group_issues = []


class FightHistory:
    """Unbounded list of completed fight summaries."""

    def __init__(self):
        self.fights = []
        self.cursor = 0
        self._live = True

    def append(self, entry: FightHistoryEntry):
        self.fights.append(entry)
        if self._live:
            self.cursor = len(self.fights) - 1

    def current(self):
        if not self.fights:
            return None
        if self._live:
            return self.fights[-1]
        return self.fights[self.cursor]

    def scroll_up(self):
        if not self.fights:
            return
        # Single-entry history: nothing to scroll to, stay live
        if len(self.fights) <= 1:
            return
        if self._live:
            self._live = False
            self.cursor = len(self.fights) - 2
        elif self.cursor > 0:
            self.cursor -= 1

    def scroll_down(self):
        if not self.fights:
            return
        if self._live:
            return
        if self.cursor < len(self.fights) - 1:
            self.cursor += 1
        if self.cursor == len(self.fights) - 1:
            self._live = True

    def snap_to_latest(self):
        self._live = True
        if self.fights:
            self.cursor = len(self.fights) - 1

    @property
    def is_live(self):
        return self._live

    @property
    def display_index(self):
        if self.cursor == -1:
            return len(self.fights)
        return self.cursor + 1

    @property
    def total(self):
        return len(self.fights)
