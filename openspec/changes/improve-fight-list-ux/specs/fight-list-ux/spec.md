# Spec Delta

## Purpose

Make reviewed fights and live fight history easy to navigate, scan, and identify in the GUI, including when a session contains many blocks or the user is not using a mouse.

## ADDED Requirements

### Requirement: Return to live monitoring from review mode

When a fight log is open for review, the application SHALL show a keyboard-accessible **Back to live** link in the review banner as well as the existing toolbar action. Activating either SHALL leave review mode and restore the current live fight list without changing how live monitoring or open fight windows are maintained.

#### Scenario: Activate the banner link by mouse

- **WHEN** a user opens a fight log for review and activates **Back to live** in the banner
- **THEN** the application exits review mode and restores the live fight list

#### Scenario: Activate the banner link by keyboard

- **WHEN** a user tabs to the banner's **Back to live** link and presses Enter
- **THEN** the application exits review mode and returns keyboard focus to the fight list

#### Scenario: Hide names while a review is open

- **WHEN** the user changes Hide names while reviewing a file
- **THEN** the banner refreshes with the current name-privacy behavior and retains its **Back to live** link

### Requirement: Describe fight replay links by context

The application SHALL label the fight-header link **Replay fight** and a death-specific link **Replay here**. Their accessible descriptions and hover text SHALL explain that the replay opens paused at the first death, the linked death, or the fight's start when there is no death, as applicable. Renaming SHALL NOT start playback automatically or alter the selected moment.

#### Scenario: Replay from a fight header

- **WHEN** a user activates **Replay fight** in a fight header
- **THEN** the replay opens paused at the first death, or at the fight's start when the fight has no deaths

#### Scenario: Replay from a death

- **WHEN** a user activates **Replay here** beside a death
- **THEN** the replay opens paused at that death

#### Scenario: Understand the replay link

- **WHEN** a user hovers a replay link or reaches it with keyboard focus
- **THEN** its description identifies the point in the fight where paused replay opens

### Requirement: Present fight rows with readable hierarchy and dates

Fight rows SHALL visually distinguish the boss name from its supporting figures while retaining explicit Kill, Wipe, and other outcome text. The fight list SHALL retain a compact single-line fight-row layout and the complete row text as its accessible and copyable content. A block header SHALL show the date when every fight in the block has the same date; fights in a block spanning multiple dates SHALL show their date on each fight row and an inclusive date range in the header.

#### Scenario: Scan a fight row

- **WHEN** a fight row is displayed
- **THEN** the boss name has stronger visual emphasis than its supporting figures and the outcome remains explicit rather than relying on color alone

#### Scenario: Read a block on one date

- **WHEN** every fight in an instance block has the same date
- **THEN** that date is shown once in the block header and each fight row shows its time

#### Scenario: Read a block spanning dates

- **WHEN** a block contains fights from more than one date
- **THEN** the header shows the date range and every fight row shows its own date and time

#### Scenario: Preserve the fight text contract

- **WHEN** a user searches, copies, or accesses a fight row with assistive technology
- **THEN** the existing complete fight summary remains available and does not depend on visual text segmentation

### Requirement: Make the selected fight persistently identifiable

The current fight SHALL remain distinguishable from unselected fights after the list loses keyboard focus. Its selected-state indicator SHALL be visible against both normal and alternating block backgrounds in light and dark themes, shall not rely on color alone, and shall not change the underlying fight text or keyboard navigation. The fight pane SHALL continue to show the selected fight.

#### Scenario: Identify selection in light and dark themes

- **WHEN** a fight is selected in either theme, whether or not the list has focus
- **THEN** a non-color selection cue distinguishes that row from both the base and alternating block backgrounds

#### Scenario: Navigate fights with the keyboard

- **WHEN** a user moves between fights using the keyboard
- **THEN** the selected cue follows the current fight and existing navigation continues to skip inert rows

#### Scenario: Select a fight at enlarged text size

- **WHEN** the application text size changes
- **THEN** the selected-state cue remains aligned with the selected fight and readable in the resized row

### Requirement: Keep the current instance context visible while scrolling

When the fight list is scrolled so that the header of the block owning the topmost visible row is no longer wholly visible, the application SHALL pin that block's header at the top of the list viewport. The topmost row may be a fight, a run summary, or a run's result with its score banner. The next block's header SHALL replace it as that block becomes the topmost visible block. The pinned header SHALL be opaque, and a fight selected with the keyboard SHALL be scrolled clear of it. The pinned header SHALL retain the existing action that opens the corresponding Instance tab.

#### Scenario: Scroll within a long block

- **WHEN** the ordinary header for the block owning the topmost visible row begins to scroll out of view
- **THEN** that block's header remains visible at the top of the fight list

#### Scenario: Scroll into the next block

- **WHEN** the next block's header reaches the pinned header
- **THEN** it pushes the previous pinned header out and becomes the visible context

#### Scenario: Activate a pinned header

- **WHEN** a user clicks the pinned header
- **THEN** the same Instance tab and fight selection behavior as clicking that block's ordinary header occurs

#### Scenario: Keep the pinned context accessible

- **WHEN** keyboard navigation or a screen reader is used while a header is pinned
- **THEN** the pinned visual copy does not add a duplicate keyboard stop or duplicate accessible header, and the selected fight remains reachable

#### Scenario: Protect content under the pinned header

- **WHEN** the pointer is over the pinned header or an underlying fight row
- **THEN** the pinned header handles its own click and hover, and the covered fight row does not receive clicks or tooltips through it
