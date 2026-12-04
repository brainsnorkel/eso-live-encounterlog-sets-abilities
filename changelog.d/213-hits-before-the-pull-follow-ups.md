### Changed
- **"first hit just before the pull"** (#213): the Damage done tab read `first hit 0.0 s before the pull` for a hit within a twentieth of a second of the fight's start, as most hits before a pull are. It now says `just before`, as a last hit a moment after the fight's end already said `just after`. A first hit on the pull's own line, or a moment after it, reads `first hit just after the pull` in place of `0.0 s after`.
- **The guide says which version a kill in your fight history was counted by** (#213): a kill keeps the figures of the version that read it, so after an update that changes how a figure is counted, a pull is for a while set against kills counted the older way. The guide also says which hits before a pull open a fight without counting in it.

### Fixed
- **A companion's hit just before the pull is on its row when its owner came back on a new unit id** (#213): the hit was in the group's damage and on no row. A zone's first fight still has that gap (#281).
