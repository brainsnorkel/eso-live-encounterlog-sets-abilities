### Added
- **About says whether a newer version exists, and has a Check for updates button** (#450): until now a missing Update button could mean that nothing was newer, that the check had failed, that checks were off, or that you had skipped the version, and nothing said which. About now says which it is and when the last check was. The button checks at once, also with the automatic checks off, and a release it finds can be updated to from there
- **About's Copy details button** (#451) puts the version, the update channel, the system and the game data version on the clipboard for a bug report, with no names or folders in it. About also links to the user guide, the issue tracker and the license

### Changed
- **About fits the screen** (#451): it was 900 pixels tall at 100% text and could not scroll, so its buttons were off the bottom of a small screen, or of any at a larger text size. It is now a small window with three tabs: About, Credits and Game data. Every link in it can be reached with Tab and opened with Enter, the grey text that was hard to read is gone, and Recent changes opens over it and comes back to it

### Fixed
- **About's credits name everyone the README does** (#451): ESO Log Tool, the Pen and crit tab's calculators and UESP's set bonus texts were missing. It also said that the game's icons and art came from your own installation; they come with the app
