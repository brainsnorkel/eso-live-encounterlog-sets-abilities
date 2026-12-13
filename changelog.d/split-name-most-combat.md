### Changed
- **A split log is named for the zone with most of its combat**, not the zone of its first fight: with logging left on from a few open-world fights into a trial, the file was `...-Alik'r-Desert.log` with the whole Ossein Cage run inside it. It is renamed as a fight ends, once another zone has more of the session's combat. One file still holds one logging session, and the split logs you already have keep their names

### Fixed
- **A line the game was still writing could be read as two**: when the rest of the line arrived during the read, the app took the two halves for two lines, lost that line in its figures and wrote it broken into the split log. Rare: one line in 235 million across 436 split logs
