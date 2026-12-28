### Fixed
- **A log with a damaged start time no longer sets off the score banner capture**: with *Capture the trial completion banner* on, a completed trial in a log whose start time had one digit too many could have grabbed the screen once a second until the app closed. A capture now never runs for longer than about 45 seconds
