### Changed
- **Windows names one publisher for the app everywhere** (#688): its entry under *Installed apps* now says **FlatMap IT Pty Ltd**, the maintainer's company, the name the installer and the app are signed with, where it said "brainsnorkel". The installer's and the app's own properties name the company and the version too; the app's were empty

### Fixed
- **The uninstaller is signed too** (#688): the installer and the app have been since 0.77.0, but the uninstaller they leave in the app's folder had no publisher, and neither had the part of the installer that runs from the temporary folder
