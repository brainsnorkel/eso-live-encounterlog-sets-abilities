### Fixed
- **An update no longer leaves the old version's files behind** (#390): the Windows installer copied each new version over the last one and removed nothing, so files that later versions stopped shipping stayed in the app's folder for good (about 40 MB after two months of updates). It now removes them once the new version is in place. Your settings, logs and pictures are kept elsewhere and are not touched

### Changed
- **The app ships only the picture formats it uses** (#390): PNG, JPEG, ICO and WebP. The readers for GIF, SVG, TIFF and three more formats came along with every build and were never used
