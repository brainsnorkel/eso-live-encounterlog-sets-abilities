# Spec Delta

## Purpose

Provides stable display and history identity for explicitly configured multi-boss encounters. Fight names, run summaries, and kill comparisons identify the encounter consistently without conflating the individual bosses' combat measurements.

## ADDED Requirements

### Requirement: Stable names for configured multi-boss encounters

The system MUST identify a configured encounter when any known member is positively identified in that encounter, regardless of which member received the most damage, appeared first, or met the ordinary boss-share threshold. The encounter name and member order MUST be stable. Members that are not observed MUST NOT be treated as having taken damage, lost health, or died. Fights without a configured encounter MUST retain their existing naming behavior.

#### Scenario: Lucent Citadel member produces the same encounter name
- **WHEN** a fight in Lucent Citadel identifies Count Ryelaz or Zilyesset as its boss
- **THEN** the fight is named "Count Ryelaz and Zilyesset"

#### Scenario: Maw of Lorkhaj member produces the same encounter name
- **WHEN** a fight in Maw of Lorkhaj identifies Vashai or S'kinrai as its boss
- **THEN** the fight is named "Vashai and S'kinrai"

#### Scenario: One member is below the ordinary boss-share threshold
- **WHEN** a configured encounter member is identified but its partner contributes less than the ordinary boss-share threshold
- **THEN** the fight retains the configured encounter name and does not infer damage or health for the partner

#### Scenario: Unconfigured fights keep their current title
- **WHEN** a fight contains no positively identified member of a configured encounter
- **THEN** its title is determined by the existing naming behavior

### Requirement: Preserve per-boss combat attribution

The system MUST retain the actual pull boss and that unit's health, death state, and damage as the basis for existing per-boss metrics. The verdict MUST also ask what each damaged member was last seen at, since a member that goes down gets up again while another lives (issue #382). A combined encounter title MUST NOT imply that unobserved members were killed or that a per-boss health value represents the whole encounter.

#### Scenario: Kill verdict does not redundantly name an encounter member
- **WHEN** a configured encounter member is the pull boss and the fight title is the combined encounter name
- **THEN** the kill text does not append that member as a conflicting boss name

#### Scenario: A member last seen alive over a dead group is no kill
- **WHEN** a configured encounter's pull has a member last seen above the health that reads as a kill, and half the group or more was dead at the end, the logging player was dead, that member has no death line, or no member was last seen down
- **THEN** the pull does not read as a kill, whatever death line the log holds, and its text names a member that was still up beside its health

#### Scenario: Wipe health remains attributable to the measured boss
- **WHEN** a configured encounter ends in a wipe and the displayed health belongs to one member
- **THEN** the text identifies that member when needed to disambiguate its health value

#### Scenario: An unobserved member does not change the verdict
- **WHEN** only one configured member's death, health, or damage is observed
- **THEN** the verdict is read from that member alone

### Requirement: Group configured encounter pulls consistently

The system MUST treat pulls identified as the same configured encounter as one run even when their threshold-filtered boss lists contain different single members. Run summaries and session recaps MUST use the same stable encounter name as fight titles. Existing kill boundaries and cut-fight continuation rules MUST remain in effect.

#### Scenario: Alternating members remain one run
- **WHEN** consecutive non-kill pulls in the same configured encounter identify different members, including with single-member boss lists
- **THEN** they are grouped into one run

#### Scenario: Encounter run ends at a kill
- **WHEN** a pull in the configured encounter is a kill
- **THEN** the run ends according to the existing kill boundary

#### Scenario: Run name is independent of member frequency
- **WHEN** a run of a configured encounter has pulls led by either member
- **THEN** its summary and session recap use the configured name and member order rather than selecting names by pull frequency

#### Scenario: One mixed pull does not rename a run
- **WHEN** at least half of a run's pulls are of the configured encounter and another pull of it also damaged an unrelated boss
- **THEN** the run keeps the configured name

#### Scenario: A run's best health names its member
- **WHEN** a configured encounter's run is summarised by its lowest boss health
- **THEN** the summary names the member that health belongs to

### Requirement: Combine legacy kill history by encounter

The system MUST include eligible historical kills filed under either configured member when showing a configured encounter's kill comparisons and player history. Each fight MUST be counted at most once. Zone, difficulty, before-time, roster, game-version, and continued-tail eligibility MUST remain unchanged.

#### Scenario: Legacy member names contribute to one encounter history
- **WHEN** an encounter comparison is requested and earlier indexed kills are filed under either member's legacy name
- **THEN** all eligible kills for that configured encounter are included in the comparison

#### Scenario: Legacy names in another client language contribute too
- **WHEN** a configured encounter's pull names its members in a language the aliases do not cover, and earlier kills name only those members
- **THEN** those kills are included in the comparison

#### Scenario: Current and future fights are not included as earlier kills
- **WHEN** an encounter comparison is requested for a fight at a given start time
- **THEN** the fight itself and kills at or after that time are excluded

#### Scenario: Other zones and difficulties remain separate
- **WHEN** legacy member names occur in a different zone or difficulty
- **THEN** those kills are excluded from the requested encounter history

#### Scenario: Duplicate indexed fights are not counted twice
- **WHEN** the same stored fight is reachable through both legacy member aliases
- **THEN** it contributes only once to the encounter comparison

#### Scenario: Continued-tail kills remain excluded
- **WHEN** a legacy kill record is marked as a continuation of a cut fight
- **THEN** it remains excluded from the earlier-kill history

#### Scenario: A newly unrecognized fight is not reclassified by its name
- **WHEN** a new fight is explicitly not identified as a configured encounter and its stored name matches a configured member
- **THEN** loading its history record preserves that non-match instead of inferring encounter identity from the name
