# Spec Delta

## Purpose

Says which columns a row of the fight list has, so that times, results, lengths and DPS can be read down the list, and what a list too narrow for all of them leaves out.

## ADDED Requirements

### Requirement: A fight row ends in its DPS

Each fight row SHALL show, from the left, the time, the name, how a boss pull ended, the `ⓘ`, the deaths, the length and the group's DPS. The DPS SHALL be the last column on boss and trash rows alike, and nothing SHALL be drawn to its right.

#### Scenario: A boss pull and a trash fight

- **WHEN** the list holds a boss pull and a trash fight that both did damage
- **THEN** both DPS figures end at the same place at the list's right edge
- **AND** neither row has a bar

#### Scenario: A new best pull

- **WHEN** a boss pull comes in with a higher DPS than the others under its header
- **THEN** no bar or other mark in the other fights' rows changes

### Requirement: Only the length gives way in a narrow list

When the name would have less than its least width, the list SHALL leave out the length, on every row at once, and no other column. The length SHALL stay in the time's hover. A list too narrow even so SHALL scroll sideways.

#### Scenario: The default window

- **WHEN** the list is 360 px wide at 100% text in the Windows 11 look
- **THEN** every fight row shows its length and its DPS

#### Scenario: A narrower list

- **WHEN** the list is too narrow for every column
- **THEN** no fight row shows its length, and the DPS figures still line up

### Requirement: The DPS hover explains the figure alone

Hovering the DPS SHALL say that it is the group's and, for a boss pull, SHALL give the group's boss DPS. It SHALL NOT compare the pull with another.

#### Scenario: Hovering a boss pull's DPS

- **WHEN** the pointer rests on a boss pull's DPS
- **THEN** the hover has the group DPS and the boss DPS, on one line

#### Scenario: Hovering a trash fight's DPS

- **WHEN** the pointer rests on a trash fight's DPS
- **THEN** the hover has the group DPS alone
