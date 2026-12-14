### Fixed
- **A version you skip stays skipped** (#398): on the Beta channel, skipping a second version brought the first one back, and on either channel a check running at the moment you skipped a version could offer it again straight away
- **Skipping a beta offers the release below it at the next check** (#398), when that is newer than yours and you have not skipped it too. Until now it appeared only after a restart
