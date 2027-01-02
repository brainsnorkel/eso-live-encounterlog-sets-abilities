#!/usr/bin/env python3
"""Assemble docs/design.md from the design notes kept in the code.

The explanation of each hard problem (what the log carries, which data
source is trusted, why a rule was chosen after measuring real logs) lives
in the docstring or a tagged comment block of the code that solves it, so
that a change to the code is made next to the reasoning it has to honour.
This script extracts those notes into one document; it never holds text of
its own. To add a topic, add an entry to TOPICS. To change the text, edit
the code and rerun:

    python scripts/build_design_doc.py

A source is either ``path:Qualified.name`` (that definition's docstring;
``path`` alone is the module docstring) or ``path#Title`` (the comment
block that starts with a line ``# Design: Title``, read until the first
line that is not a comment at the same indentation).
"""

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "design.md"

# (heading, [sources])
TOPICS = [
    ("The encounter log: unit states and effects", [
        "src/esolog_tail.py:ESOLogAnalyzer._handle_effect_changed",
    ]),
    ("Fight boundaries: fights the game cuts in two", [
        "src/esolog_tail.py#Fights the game cuts in two",
        "src/esolog_tail.py:ESOLogAnalyzer._continues_last_fight",
        "src/esolog_tail.py:ESOLogAnalyzer._resume_last_fight",
        "src/esolog_tail.py#A death just after END_COMBAT",
    ]),
    ("Fight boundaries: combat with no enemy", [
        "src/esolog_tail.py:ESOLogAnalyzer._note_enemy_met",
    ]),
    ("Fight boundaries: the hits before the line and the group fighting on", [
        "src/waiting_hits.py",
    ]),
    ("The fight's opener", [
        "src/fight_opener.py",
    ]),
    ("Starting mid-session", [
        "src/esolog_tail.py:LogFileMonitor._load_latest_session",
    ]),
    ("Log freshness", [
        "src/log_freshness.py",
        "src/gui/log_state.py",
    ]),
    ("Roles", [
        "src/esolog_tail.py:infer_player_role",
        "src/build_issues.py:tank_sign",
        "src/pools.py",
    ]),
    ("Class skill lines and subclassing", [
        "src/eso_sets.py",
    ]),
    ("Ability icons and ESO-Hub links", [
        "src/ability_icons.py",
        "src/gui/icon_cache.py",
        "scripts/extract_ability_icons.py",
    ]),
    ("Scribed skills and their scripts", [
        "src/scribing.py",
    ]),
    ("Werewolf form: the bar the log never writes", [
        "src/werewolf.py",
    ]),
    ("Cast counts and casts per minute", [
        "src/casts.py",
    ]),
    ("Magicka, stamina and ultimate spent and gained", [
        "src/resources.py",
    ]),
    ("Companions: a row of their own under their owner", [
        "src/companions.py",
    ]),
    ("Members who leave, come back, or come back on another character", [
        "src/presence.py",
    ]),
    ("Anonymous members told apart by a letter", [
        "src/anon_names.py",
    ]),
    ("Builds: gear, weapon types, armor weights, mundus and food", [
        "src/player_build.py",
        "scripts/generate_weapon_types.py",
        "scripts/generate_armor_weights.py",
    ]),
    ("Perfected and normal pieces of one set", [
        "src/player_build.py:family_counts",
        "src/pen_crit.py:table_sets_worn",
        "src/gui/fight_render.py:set_entries",
    ]),
    ("Set names", [
        "src/gear_set_database.py",
        "scripts/generate_gear_data.py",
        "scripts/check_client_names.py",
    ]),
    ("Set buffs: which set a Major or Minor buff came from", [
        "scripts/generate_set_buffs.py",
        "src/set_text.py:sets_behind",
        "src/set_text.py:SetBuffRecorder",
    ]),
    ("Set text in the hovers, and hover text from the keyboard", [
        "src/set_text.py",
        "src/gui/fight_render.py:set_hovers",
        "src/gui/fight_view.py:FightView._show_key_tip",
    ]),
    ("Game data against the game's version: the staleness check", [
        "src/data_staleness.py",
        "scripts/stamp_data_version.py",
        "scripts/check_data_staleness.py",
    ]),
    ("Bundled data in a frozen build, and the check of every build", [
        "src/ability_icons.py:bundle_root",
        "src/self_check.py",
    ]),
    ("What a build holds: its picture readers, and what an update leaves", [
        "src/gui/picture_readers.py",
        "src/self_check.py:picture_formats",
        "scripts/check_installer_update.py",
        "scripts/check_installer_cases.py",
    ]),
    ("Solo dungeons: the run's Misfortunes", [
        "src/misfortunes.py",
    ]),
    ("Penetration and critical damage: the spreadsheet from the log", [
        "src/pen_crit.py",
        "scripts/generate_set_offense.py",
        "src/gui/build_render.py:_pen_crit_html",
    ]),
    ("Credited DPS: what tanks and healers add to the others' hits", [
        "src/credit.py",
        "src/credit_table.py",
        "src/gui/credit_render.py",
        "scripts/generate_effect_times.py",
        "scripts/check_credit_values.py",
    ]),
    ("The bars against the cap on the Pen and crit tab", [
        "src/gui/cap_bar.py",
        "src/pen_crit.py:_source_average",
    ]),
    ("Section headings: the one element Qt rich text draws a rule on", [
        "src/gui/build_render.py:_heading_html",
    ]),
    ("Possible build issues: what the log proves about a build", [
        "src/build_issues.py",
        "src/build_issues.py:BuildIssueTracker",
        "src/build_issues.py:GroupBuffCredit",
        "scripts/generate_weapon_skill_lines.py",
    ]),
    ("Possible group issues: what a large group went without or doubled", [
        "src/group_issues.py",
    ]),
    ("Tracked effects: the uptime line as rules anyone can paste", [
        "src/effect_rules.py",
        "src/effect_rules.py:EffectTracker",
        "src/effect_rules.py:EffectTracker.snapshot",
        "src/esolog_tail.py:CombatEncounter.fight_units",
        "src/app_config.py:AppConfig.reload",
    ]),
    ("The settings file: what was typed by hand, damage, two copies of the app", [
        "src/app_config.py",
    ]),
    ("Taunts", [
        "src/esolog_tail.py#Taunts",
        "src/esolog_tail.py:mark_taunt_slots",
    ]),
    ("What a boss is: the game's flag and its exceptions", [
        "src/boss_units.py",
    ]),
    ("Names for known multi-boss encounters", [
        "src/boss_encounters.py",
    ]),
    ("What counts as damage", [
        "src/esolog_tail.py#What counts as damage",
        "src/esolog_tail.py:CombatEncounter.group_enemy",
        "src/esolog_tail.py:CombatEncounter.note_left_out_hit",
    ]),
    ("Dps time and the damage window: parity with Combat Metrics", [
        "src/esolog_tail.py#Dps time",
        "src/damage_stats.py",
        "src/damage_stats.py:dps_time_s",
        "src/gui/damage_render.py",
        "src/gui/dps_graph.py",
    ]),
    ("Pets: whose damage and healing they are", [
        "src/esolog_tail.py:CombatEncounter.track_pet_ownership",
        "src/esolog_tail.py:CombatEncounter.add_damage_to_player",
    ]),
    ("Split files: one per session, continued rather than copied", [
        "src/esolog_tail.py:LogSplitter",
        "scripts/dedupe_splits.py",
    ]),
    ("A trial's result, and the fight list in blocks by instance", [
        "src/trial_result.py",
        "src/gui/fight_list.py",
        "src/gui/fight_columns.py",
    ]),
    ("An Infinite Archive run: the arc, cycle and stage of each fight", [
        "src/archive_run.py",
    ]),
    ("An Infinite Archive fight: each player's Verses and Visions", [
        "src/verses_visions.py",
        "src/gui/verses_visions_render.py",
    ]),
    ("Instance art: a trial's or an arena's painting on its header and its tab", [
        "src/gui/instance_art.py",
        "scripts/extract_instance_art.py",
        "src/gui/banner_thumb.py",
    ]),
    ("Players' own icons, from the LibCustomIcons addon", [
        "src/gui/player_icons.py",
        "src/player_icon_book.py",
        "src/addon_folder.py",
        "src/dds_texture.py",
        "src/gui/fight_view.py:FightView._icons_step",
    ]),
    ("A player's role as an icon", [
        "src/gui/role_icons.py",
    ]),
    ("Kill or wipe, time dead, and a boss's pulls in a row", [
        "src/pull_outcome.py",
        "src/evening_pulls.py",
    ]),
    ("The session recap: the fight list as text for Discord", [
        "src/session_recap.py",
        "src/fight_blocks.py",
    ]),
    ("Fight history across sessions: the index of boss fights", [
        "src/fight_index.py",
    ]),
    ("Death recaps", [
        "src/death_recap.py",
        "src/esolog_tail.py:ESOLogAnalyzer._note_zero_state",
    ]),
    ("Kinds of damage: direct or over time, area or single target, Martial or Magical", [
        "src/damage_kinds.py",
    ]),
    ("The damage taken window: by source and by healer, over the whole fight", [
        "src/gui/taken_render.py",
        "src/gui/taken_render.py:merged_abilities",
    ]),
    ("Healing done: a player's heals, their own included, by ability and by player", [
        "src/gui/fight_render.py:healing_token_parts",
        "src/damage_kinds.py:healing_done",
        "src/gui/healing_render.py",
    ]),
    ("The Healing tab: the group's healing and shields, by who gave them", [
        "src/healing_sources.py",
        "src/gui/group_healing_render.py",
    ]),
    ("The player window: one window, a tab for each link", [
        "src/gui/player_window.py",
        "src/gui/window_place.py",
        "src/gui/page_picture.py",
    ]),
    ("The fight's tabs: Fight, Deaths, Events, DPS graph, Healing and Instance", [
        "src/gui/fight_tabs.py",
        "src/gui/main_window.py:MainWindow._show_fight",
        "src/gui/summary_render.py",
        "src/gui/fight_deaths_render.py",
        "src/gui/instance_render.py",
    ]),
    ("The Events tab: a fight's notable events, in order", [
        "src/fight_events.py",
        "src/event_rows.py",
        "src/gui/events_tab.py",
    ]),
    ("The Events tab: one player's actions", [
        "src/fight_casts.py",
        "src/action_rows.py",
    ]),
    ("The buff timeline", [
        "src/effect_rules.py:EffectTracker.record",
        "src/effect_summary.py",
        "src/gui/timeline_strip.py:paint_sparse_span",
    ]),
    ("Split log retention: zipping old splits and moving older ones to the Recycle Bin", [
        "src/split_retention.py",
        "src/recycle_bin.py",
        "src/log_open.py",
    ]),
    ("Split files for an instance: from a fight to its session's split", [
        "src/session_splits.py",
        "src/gui/fight_render.py:split_lines_html",
    ]),
    ("The GUI and the engine thread", [
        "src/gui/engine_worker.py",
        "src/gui/main_window.py:MainWindow._on_monitoring_restarting",
        "src/gui/main_window.py#Qt objects are freed on the UI thread",
        "src/gui/main_window.py:MainWindow._fight_changed",
        "src/gui/fight_view.py#Steps after the page is laid out",
        "src/gui/fight_view.py:FightView.keeping_place",
    ]),
    ("Reviews: a thread of their own, and where a large log is cut", [
        "src/review_load.py",
        "src/gui/review_runner.py",
    ]),
    ("Re-reading one fight: where its lines are in the log", [
        "src/fight_locator.py",
        "src/fight_reread.py",
        "src/portals.py",
        "src/deluge.py",
    ]),
    ("Positions: a moment held still, and played back", [
        "src/gui/positions_window.py",
        "src/gui/positions_canvas.py",
        "src/gui/positions_trails.py",
        "src/gui/positions_ticks.py",
        "src/gui/positions_shade.py",
        "src/gui/positions_room.py",
        "src/gui/positions_walls.py",
        "src/gui/positions_map.py",
        "src/gui/positions_tilt.py",
        "src/gui/positions_stacks.py",
        "src/gui/main_window.py:MainWindow.show_moment",
    ]),
    ("Positions: a buff, who has it and who gave it", [
        "src/replay_buffs.py",
        "src/gui/positions_buffs.py",
    ]),
    ("The walls of the game's maps", [
        "src/map_outlines.py",
        "scripts/extract_map_outlines.py",
        "scripts/map_tracer/__init__.py",
        "scripts/map_tracer/parchment.py",
        "scripts/map_tracer/shade.py",
    ]),
    ("The trial bosses' rooms, from the game's 3D models", [
        "src/map_rooms.py",
        "scripts/extract_boss_rooms.py",
        "scripts/boss_rooms/rooms.py",
        "scripts/boss_rooms/client.py",
        "scripts/boss_rooms/granny.py",
        "scripts/boss_rooms/skins.py",
        "scripts/boss_rooms/places.py",
        "scripts/boss_rooms/ground.py",
        "scripts/boss_rooms/picture.py",
    ]),
    ("Markers that addons place in the world: what Elms Markers, M0R Markers and Breadcrumbs save", [
        "src/addon_markers.py",
        "src/addon_markers.py:addons_folder",
        "src/addon_markers.py:read",
        "src/addon_markers.py:_book",
        "src/lua_tables.py",
        "src/addon_markers.py:decode_elms",
        "src/addon_markers.py:decode_m0r",
        "src/addon_markers.py:_m0r_book",
        "src/addon_markers.py:decode_breadcrumbs",
    ]),
    ("Markers that addons place in the world: Crutch Alerts", [
        "src/crutch_markers.py",
    ]),
    ("Markers that addons place in the world: from the world to the log's map", [
        "src/map_world.py",
        "scripts/extract_map_world.py",
        "scripts/check_map_world.py",
        "scripts/check_map_world.py:needed",
        "scripts/check_map_world.py:written_share",
        "scripts/check_map_world.py:whole_part",
        "scripts/check_map_world.py:off_the_lesser",
        "scripts/check_map_world.py:suggested",
    ]),
    ("Markers that addons place in the world: on the Fight replay", [
        "src/gui/positions_markers.py",
        "src/gui/positions_markers.py:names_a_player",
        "src/gui/positions_markers.py:signed",
        "src/gui/positions_markers.py:_stamp",
        "src/gui/positions_markers.py:_trim",
        "src/gui/positions_markers.py:_flat",
        "src/gui/positions_window.py:logger_of",
        "src/gui/positions_window.py:PositionsWindow._ask_markers",
        "src/gui/positions_markers.py:fetch",
        "src/gui/positions_window.py:PositionsWindow._ready_markers",
        "src/gui/main_window.py:MainWindow._build_marker_reads",
        "src/gui/positions_window.py:markers_menu_words",
    ]),
    ("Before the first fight: the archive line and recent activity", [
        "src/recent_activity.py",
        "src/gui/activity_render.py",
    ]),
    ("Updates: the schedule, the conditional request and the button", [
        "src/update_check.py",
        "src/gui/update_poller.py",
        "src/gui/update_popup.py",
        "src/gui/about.py",
    ]),
    ("Recent changes: the app's own change history", [
        "src/change_history.py",
        "src/gui/changes_dialog.py",
    ]),
    ("Releases: every tag a beta, and a beta made Stable", [
        "scripts/release.py",
        "scripts/release.py:follow",
        "scripts/changelog_check.py",
        "scripts/release_guard.py",
        "scripts/promote_release.py",
        "scripts/build_site.py",
    ]),
    ("Taunt marks that pulse in a text page", [
        "src/gui/icon_cache.py:ringed",
        "src/gui/fight_view.py:FightView._pulse_step",
    ]),
    ("Hidden names: the stand-in behind the blur", [
        "src/gui/name_mask.py",
    ]),
    ("Text from outside the app: never read as markup", [
        "src/gui/plain_text.py",
        "src/eso_log_structures.py:plain_line",
        "src/gui/plain_text.py:notes_document",
    ]),
    ("Links in the fight pane: the hover cue, the dps glyphs and what a screen reader hears", [
        "src/gui/fight_view.py",
        "src/gui/fight_view.py:FightView._show_hover_cue",
        "src/gui/glyphs.py",
    ]),
    ("The text size", [
        "src/gui/text_size.py",
    ]),
    ("Pop-ups", [
        "src/gui/popup.py",
        "src/gui/popup.py:PopupText",
        "src/gui/main_window.py:MainWindow._close_fight_popups",
    ]),
    ("The trial score banner", [
        "src/banner_capture.py",
        "src/banner_choices.py",
        "src/game_window.py",
        "src/desktop_duplication.py",
        "src/gui/banner_burst.py",
        "src/gui/banner_choice_dialog.py",
    ]),
]


def _definition(tree, qualname):
    """The AST node for ``Class.method`` or ``function`` at module level."""
    parts = qualname.split(".")
    scope = tree
    node = None
    for part in parts:
        node = next((n for n in scope.body
                     if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                     and n.name == part), None)
        if node is None:
            return None
        scope = node
    return node


def _comment_block(lines, title):
    """A tagged comment block: (start line number, text)."""
    tag = re.compile(r"^(\s*)#\s*Design:\s*" + re.escape(title) + r"\.?\s*(.*)$")
    for i, line in enumerate(lines):
        m = tag.match(line)
        if not m:
            continue
        indent = m.group(1)
        text = [m.group(2).strip()] if m.group(2).strip() else []
        for follow in lines[i + 1:]:
            if follow.startswith(indent + "#"):
                text.append(follow[len(indent) + 1:].strip())
            else:
                break
        return i + 1, " ".join(t for t in text if t)
    return None, None


def extract(source):
    """(title, relative path, line, text) for one source spec."""
    if "#" in source:
        path, title = source.split("#", 1)
        lines = (ROOT / path).read_text(encoding="utf-8").splitlines()
        line, text = _comment_block(lines, title)
        if text is None:
            sys.exit(f"no comment block '# Design: {title}' in {path}")
        return title, path, line, text
    if ":" in source:
        path, qualname = source.split(":", 1)
    else:
        path, qualname = source, None
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    if qualname is None:
        text = ast.get_docstring(tree)
        if not text:
            sys.exit(f"{path} has no module docstring")
        return path, path, 1, text
    node = _definition(tree, qualname)
    if node is None:
        sys.exit(f"{qualname} not found in {path}")
    text = ast.get_docstring(node)
    if not text:
        sys.exit(f"{path}:{qualname} has no docstring")
    return qualname, path, node.lineno, text


def build() -> str:
    """The document's text, from the code as it stands."""
    out = [
        "# Design notes",
        "",
        "How ESO Log Tail solves the problems that are not obvious from the code's",
        "shape: what the encounter log really carries, which game data is trusted",
        "for what, and the rules chosen after measuring real logs. Every note here",
        "is the docstring or a tagged comment of the code it describes, collected by",
        "`scripts/build_design_doc.py`; edit the code, then rerun the script. The",
        "link under each note is where it lives.",
        "",
    ]
    for heading, sources in TOPICS:
        out += [f"## {heading}", ""]
        for source in sources:
            title, path, line, text = extract(source)
            label = title if title != path else path
            # The document sits in docs/, so links climb one level
            out += [f"### {label}", "",
                    f"*[{path}:{line}](../{path.replace(chr(92), '/')}#L{line})*", ""]
            # Docstrings are indented prose; keep paragraphs and code blocks
            for para in text.strip().split("\n\n"):
                stripped = para.strip("\n")
                if stripped.startswith("    "):
                    out += ["```", stripped, "```", ""]
                else:
                    out += [stripped, ""]
    return "\n".join(out).rstrip() + "\n"


def render():
    OUT.write_text(build(), encoding="utf-8")
    return len(TOPICS)


def is_current(path=OUT) -> bool:
    """True when *path* holds what the code would build now. The release
    commit rebuilds the document and the release job checks it (issue
    #134): between releases it may lag the docstrings, at a tag it may not."""
    return path.is_file() and path.read_text(encoding="utf-8") == build()


if __name__ == "__main__":
    if sys.argv[1:] == ["--check"]:
        if not is_current():
            sys.exit(f"{OUT.relative_to(ROOT)} is not what the code builds: the release "
                     f"commit should have rebuilt it (python scripts/release.py, or "
                     f"python scripts/build_design_doc.py)")
        print(f"{OUT.relative_to(ROOT)} is current")
    else:
        n = render()
        print(f"wrote {OUT.relative_to(ROOT)} from {n} topics")
