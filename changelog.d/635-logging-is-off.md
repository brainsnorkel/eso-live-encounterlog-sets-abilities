### Added
- **The app says when logging is off in the game** (#635): when the game has closed its log, the status bar says `Logging is off in the game since 21:14` in amber, where it stayed green for two minutes and then gave only an age. The page before the first fight says it too, with how to turn logging on, where it said "Monitoring Encounter.log" however old the log was. A log that just stopped more than half an hour ago reads `Nothing new for 34m`, and the page asks whether logging is on
- **The first page's addresses are links** (#635): the two addons that turn logging on, the guide's First run, and Settings for the log's place. When no log folder is found, the page names the folders it looked in

### Changed
- **The status bar tells its states apart in words** (#635), not by the colour alone: `Logging` while the log is being written, then `Last entry`, then `Nothing new for`. A date stands only before a time of another day
