### Fixed
- **The score banner capture never runs for longer than about 45 seconds**: with *Capture the trial completion banner* on, a completed trial in a log whose start time was damaged into a date far in the future could set off a capture that grabbed the screen once a second until the app closed, and no later banner was captured. Such a trial now starts no capture
