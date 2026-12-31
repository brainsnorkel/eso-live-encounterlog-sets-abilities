"""
Fight history data structures shared by the engine and frontends.

FightHistoryEntry is the per-fight summary contract: everything a frontend
needs to render a completed fight. FightHistory is the session-scoped list
of those summaries.
"""


class FightHistoryEntry:
    """Compact summary of a completed fight for frontend display."""
    __slots__ = ['timestamp', 'zone_name', 'is_vet', 'duration_s', 'group_dps',
                 'group_boss_dps', 'deaths', 'players', 'buff_summary', 'opener', 'monster_first',
                 'trial_result', 'ended_at', 'boss_name',
                 'death_recaps', 'tracked', 'dps_time_s', 'boss_dps_time_s',
                 'damage_series', 'pen_crit', 'player_names', 'misfortunes',
                 'zone_id', 'difficulty', 'pull', 'time_dead', 'banner_path', 'banner_choices', 'game_version',
                 'session_stamp', 'locator', 'events', 'casts', 'healing', 'group_issues',
                 'boss_hit_window', 'archive', 'verses_visions', 'hit_abilities', 'log_stopped', 'trial_run',
                 'credit']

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
        # play_issues (what they did in this fight that hurt others, behind the same (i),
        # only on a row that has one, see deluge),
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
        # Which run of a trial or an arena the fight was in: the run's start
        # in Unix ms as the log writes it, a string (BEGIN_TRIAL, or
        # TRIAL_INIT on coming back into it), by which the fight list tells
        # a new instance from a walk back in (fight_blocks). '' where the
        # log gives none: a normal run, a dungeon, the open world
        self.trial_run = ""
        # The run's score banner saved from the screen (banner_capture,
        # issue #167): a Path, set by the GUI when captured or found
        self.banner_path = None
        # The pictures to choose it from when the capture confirmed none
        # (banner_choices.Choices), set by the GUI; None for none
        self.banner_choices = None
        self.boss_name = ""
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
        # uptime line's item), intervals and, for a rule measured over
        # boss_hit_window, fight_pct, its uptime over the whole fight (see
        # effect_rules.EffectTracker.snapshot); [] when there are no rules
        self.tracked = []
        # The time the group was hitting a boss, [[start_ms, end_ms], ...]
        # into the fight (effect_rules.boss_hit_window, issue #422): what the
        # boss rows' figures are shares of. [] in a fight without a boss
        self.boss_hit_window = []
        # The group-provided penetration and critical damage of the fight
        # (pen_crit.fight_fields): the cap, the debuffs on the bosses with
        # uptime and casters, and the damage-weighted histograms; each
        # player's own part is their 'pen_crit' dict. None on an entry built
        # without it
        self.pen_crit = None
        # Credited DPS (credit.fight_fields, issue #576): {'on' ('boss', or
        # '' in a fight in which no boss was hit), 'damage'}; a tank's or
        # healer's figures are their row's 'credit', None on another's.
        # A DPS is over boss_dps_time_s (damage_stats.dps).
        # None on an entry built without it
        self.credit = None
        # A solo dungeon run's Misfortunes, [name, text] each, as the logging
        # player carried them (misfortunes.py); [] for a run without any,
        # None outside a solo dungeon and on an entry built without them
        self.misfortunes = None
        # Where the fight was in an Infinite Archive run (archive_run.place):
        # {'run', 'arc', 'cycle', 'stage'}, the run's start in Unix ms as the
        # log writes it and the three counted from 1; None outside the
        # Archive, in a run whose beginning was not read, and on an entry
        # built without it
        self.archive = None
        # The Verses and Visions held in the Infinite Archive as the fight
        # began (verses_visions.fight_field): {'side_room', 'players'}, one
        # {'name', 'is_local', 'picks'} for each player a PLAYER_INFO came for,
        # the logging player first, a pick being [kind, name, count, text];
        # None outside the Archive and on an entry built without it
        self.verses_visions = None
        # Kill or wipe (pull_outcome.pull_record): boss, bosses, outcome
        # ('kill', 'wipe', 'left', 'unseen' or 'stopped'), health_start and
        # health_left (the boss's %, None when no line carried it),
        # health ({boss: [start, left]}), boss_died, players, dead_at_end
        # (record ids), out_at_end (those of them up again by their own
        # revive, issue #223), local_dead_at_end, start_s and end_s (Unix
        # seconds, None without the log's start), zone and continues (it
        # carries on the last pull); log_stopped, True and there only when
        # the log stopped with the fight still in combat (issue #460). None
        # in a fight without a named boss the players damaged. New pulls carry encounter_id: a known pair's
        # key, or "" for no match (boss_encounters). Legacy pulls omit it;
        # twins_died are those of the pair with a death line in the fight;
        # boss and health still name the individual unit
        self.pull = None
        # Whether the log stopped with the fight still in combat (issue
        # #460): END_LOG, a replay's last line or a crash. A pull says it
        # too; this says it of a fight with none, trash or a boss nobody
        # had hit, which shows Logging stopped (issue #474)
        self.log_stopped = False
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
        # The name and icon of every ability that hit or healed a player
        # in the fight, its lead-in included (ability id -> (name, icon
        # stem)), for the Fight replay window's hits (issue #446); {} on
        # an entry built without them
        self.hit_abilities = {}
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

    def append(self, entry: FightHistoryEntry):
        self.fights.append(entry)
