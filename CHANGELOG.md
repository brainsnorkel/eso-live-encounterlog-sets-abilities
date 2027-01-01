# Changelog

All notable changes to the ESO Live Encounter Log Sets & Abilities Analyzer will be documented in this file.

## [0.90.0] - 2027-01-01

### Changed
- **The second working paper is shorter, plainer and has a new name** (#690): [Good choices for ESO Trial Group composition](https://esologtail.com/research/trial-support-builds/), version 0.5, opens with what to run and why, with the data behind each choice, and the notes on its picture say plainly what each figure counts, with the gain also put in damage dealers: roughly one to one and a half damage dealers' worth. The picture is now landscape, and it and every page of the PDF carry the paper's address. The study's results are the same as before, and it now says they cover bosses only, not trash or adds

### Fixed
- **A Lucent Echoes wearer no longer gets the set's 11 critical damage** (#695): the set gives it to group members who do not wear it. It is gone from the wearer's Pen and crit tab and from their part of the Crit damage row on the timeline, and credited DPS changes slightly on their hits. A tank or healer who wears normal and perfected pieces of it together now also gets their credit where the buff was up before the log began

## [0.89.0] - 2027-01-01

### Added
- **A second working paper is on the project's site**: [In ESO: Which tank, healer and support builds typically help a trial group the most?](https://esologtail.com/research/trial-support-builds/) It answers with a set-up for two tanks, two healers and a support damage dealer in a veteran trial, chosen by the boss damage it adds in a model of real hits. It does not measure who survives, and no group in the logs played all of it together.

### Changed
- **The home page now lives at [esologtail.com](https://esologtail.com/)** (#676), the address **About…** and copied builds already show. The downloads and the paper on group buffs are there too. Old links, under `xop.co`, lead to the same pages
- **The paper on group buffs is corrected** (#680): [version 0.8](https://esologtail.com/research/group-buff-values/) says that Major Brutality added 8.2% to a trial group's boss damage and 7.2% to a four-player group's, where it said 6.0% and 5.1% in the fights that had it. That makes it the second largest single effect in both, after Major Breach. The measurement had taken a player's buffs as ended when they died, although many stay on, and it had missed buffs that were up before the log began
- **Credited DPS uses the corrected values** (#680): a hit counts as 8.9% larger from Major Brutality or Sorcery in a trial (it was 8.4%), 6.0% from Major Berserk (5.6%) and 2.8% from Standard of Might (3.5%; in a group of two to four 3.6%, it was 5.8%), which had been measured together with the larger buff that only its caster gets. The other buffs move by less than 0.3 points. Most tanks' and healers' figures change little
- **Windows names one publisher for the app everywhere** (#688): its entry under *Installed apps* now says **FlatMap IT Pty Ltd**, the maintainer's company, the name the installer and the app are signed with, where it said "brainsnorkel". The installer's and the app's own properties name the company and the version too; the app's were empty

### Fixed
- **Credited DPS counts a buff only while it is really up** (#680): a player who wears Powerful Assault or Pearlescent Ward, or has the Calculated Defense mastery, could be read as having the buff from that alone, and then whoever really gave it to them got no credit for their hits. An effect of the Dragonknight Standard that adds no damage was counted as its Standard of Might as well
- **The uninstaller is signed too** (#688): the installer and the app have been since 0.77.0, but the uninstaller they leave in the app's folder had no publisher, and neither had the part of the installer that runs from the temporary folder

## [0.88.0] - 2026-12-31

### Added
- **An Infinite Archive fight names the Verses and Visions each player held** (#454): a line for each player under the fight's header, `Verse: Swift Gale · Visions: Focused Efforts ×2, Targeted Ire, +7 more`, as the fight began. Hover a name for what it does, or the last words for the rest; **Copy fight** names them all. Your partner's are there too, and a run that was under way when logging began has them as well
- **The app says when logging is off in the game** (#635): when the game has closed its log, the status bar says `Logging is off in the game since 21:14` in amber, where it stayed green for two minutes and then gave only an age. The page before the first fight says it too, with how to turn logging on, where it said "Monitoring Encounter.log" however old the log was. A log that just stopped more than half an hour ago reads `Nothing new for 34m`, and the page asks whether logging is on
- **The first page's addresses are links** (#635): the two addons that turn logging on, the guide's First run, and Settings for the log's place. When no log is found, the page names the places it looked in
- **The credits name the project's sponsor**: [FlatMap IT](https://flatmapit.com) sponsors ESO Log Tail's development, application signing and hosting services. It is the first line under **About… → Credits**, and is on the home page and in the README

### Changed
- **The status bar tells its states apart in words** (#635), not by the colour alone: `Logging` while the log is being written, then `Last entry`, then `Nothing new for`. A date stands only before a time of another day
- **Credited DPS counts each buff for what it adds on average** (#640): the measured values were the middle one of many pairs of hits, and in groups of five and more up to a third too high for eleven of twenty buffs. They are now the averages of the project's paper on group buffs, so most rows for Major Courage, Major Slayer, Minor Berserk, Pearlescent Ward and the like read a little lower
- **The Credited DPS tab's headline stands out** (#651): the overall figure is in a frame at the top of the page and in larger type, so it is the first thing seen and no longer looks like the two parts under it. The frame is the one round the Pen and crit tab's conclusion
- **The Powerful Assault and Major Slayer rows of the buff timeline show how much of the group had the buff** (#652). The sets that give them reach six players at a time, so a row that was up nearly all fight could mean that half of the group never had it. Now the bar rises and falls with the number of players who have the buff, as Touch of Z'en's does with its stacks: a full bar is everyone, half a bar six of twelve. The label is the average over the fight, `PA:41%` `of group`, so it reads lower than before, and the copied text says `Powerful Assault:41% of group`. Hover the bar for how many had it at that moment. Everyone who was in your group during the fight counts for all of it. That now includes a player who left the group before the fight ended, for the cross-hatched rows too. Your saved rules are brought along: the two lines get the word `each`, unless you gave them another id, scope or measure. Take the word out to see how long the buff was up on anyone, as before, or add it to another group buff's line to see that one this way
- **The app has a short address, [esologtail.com](https://esologtail.com/)**: it opens the home page. It is under the app's name in **About…**, and at the foot of a build copied with **Copy as picture**, in place of the long address

### Fixed
- **In the isometric view the ground of a boss's room is where the players stand** (#630): in 34 of the 72 rooms part of the floor was drawn too low or too high, so it did not lie right under the marks. In Vashai and S'kinrai's room it was about a metre off, in Yaseyla's and in Ryelaz and Zilyesset's over half a metre, in the others less. From above nothing was off
- **Marks are read on the most colourful floors too** (#630): on the orange of Bahsei's floor in the dark theme, and on red patches in Ossein Cage and Lucent Citadel in the light one, some marks stood out less than they should. The strongest colours of a floor are a little weaker now
- **Hide names empties the search** (#636): a player's name typed into **Find** stayed readable at the top of the window, and in a screenshot, after **Hide names** had turned every name on the page into blocks. The search is now emptied as the switch goes on, from the toolbar, Ctrl+H or Settings, and Ctrl+Z does not bring it back. Turning the switch off leaves a search alone
- **Off Balance, Minor Savagery and Touch of Z'en have their right worth in Credited DPS** (#640): a healer's Off Balance counted about 30% too low in a trial and as nothing in a group of two to four, Minor Savagery for about half or less, and Touch of Z'en for more than twice too much in a small group
- **A Crusher counts for what its caster's glyph takes off** (#640): 2,108 armor from an Infused weapon, 1,622 from any other, more with Torug's Pact. Before, every Crusher in Credited DPS counted as an Infused one
- **Two more places of a run at Xoryn have their ground in the fight replay** (#653): the stairs the group comes down after the Orphic Shattered Shard's room, and the court it walks out into when Xoryn dies. Players stood on an empty background in both

## [0.87.0] - 2026-12-30

### Changed
- **A split log for each instance**: with logging left on from one dungeon or trial to the next, the app now starts a new split log with your first fight in the next one, where it wrote one file for all of them, named for the largest. Each file can be reviewed on its own, and an instance's **Split log** link leads to its own file. Leaving a trial and coming back stays in one file. Split logs already written stay as they are

### Fixed
- **A damaged settings file is no longer replaced by the defaults without a word** (#491): with one comma too many in `config.json`, or the file cut short by a crash, every setting was at its default, and closing the app wrote the defaults over the file. The app now keeps the damaged file as `config.json.bad-` and the time, and says so in a red ⚠ line in the status bar. A file that another program holds as the app starts is tried again, and if that does not help it is left alone. Meanwhile the app archives nothing by itself
- **You are told when your settings cannot be saved** (#491): on a full disk, or with the file held by another program, a change in Settings was lost silently. A red ⚠ line now says so and why, Settings no longer says "saved", and the app tries again every half minute
- **Two copies of the app no longer undo each other's settings** (#491): the last one closed wrote all its settings over what had been chosen in the other. Each now saves only what was changed in it. A `config.json` that you edit while the app is open keeps your edit too, and the app goes by it from its next start. When one copy has deleting or zipping switched on and the other is given another folder, age, size or log for it, the app switches that job off and says so, as you never chose the two together
- **Settings names the rows that show a default in the place of what `config.json` has** (#491), at its top, since **Save** puts that default in the file

## [0.86.0] - 2026-12-30

### Changed
- **The bosses' rooms in the fight replay have the game's own textures** (#562): the ground under the marks is Lokkestiiz' snow, Nahviintaas' mosaic and Lucent Citadel's stone in most of their colours, from above and in the isometric view, where it was one grey before. The floor is kept dark in the dark theme and pale in the light one, so every mark stays readable on it. Tideborn Taleria's sand ring has its sea around it and the pool in its middle, so you can see who swam with Deluge. The pictures add about 4 MB to the app
- **The circle of Taleria's Deluge is filled with another blue** (#562): stronger in the dark theme, paler in the light one, so that the marks in it stay readable on the new floors. The addons' markers lie on the blue now and not under it, and the circle's rim lies over them
- **An addon's marker in a middling colour, such as pure red or mid blue, has a dark edge in the light theme and a light edge in the dark one** (#562), so that it stays readable on the new floors. Before, its edge was the light one in both themes, or the dark one in both

### Fixed
- **A wrong value in `config.json` no longer keeps Settings, or the app, from opening** (#491): one setting put wrong there by hand, a word where a number belongs or a list for a folder, was enough, and some kept the log from being read. The app now uses that setting's default and names it in a red ⚠ line in the status bar. What you typed stays in the file until you press **Save** in Settings or correct it. While a setting for the split logs or the archive is unusable, no split log is zipped or moved to the Recycle Bin by it, and `Encounter.log` is not archived by itself
- **A switch written as `"false"`, `"no"` or `"off"` in `config.json` is off** (#491): any text counted as on, so `"delete_original": "false"` deleted the log once it was archived. An age below zero for old split logs, which sent all but the newest session's to the Recycle Bin when moving them there was on, is no longer used either
- **Walls that no player sees are gone from the bosses' rooms** (#562): the game has invisible walls that stop the camera or hold players back, and the pictures showed them as rock, as the tall walls and pillars round Lokkestiiz and the boxes at Yolnahkriin. Sheets of still fog are gone too

## [0.85.1] - 2026-12-30

### Fixed
- **What the app says and does when it cannot read the log, put right in five places** (#488). With a review open, its banner said "live monitoring continues in the background" though the log was not being read; now it says that it is not. If another log took Encounter.log's place, could not be opened, and the first one came back, the app read on but wrote no more split logs, without a word; now it reads that log afresh and goes on with its split. If reading failed after a change in Settings with fights already listed, the page said that no fights were listed, or "Replaying the session…" for good; now the newest fight is shown. The page is also shown when a log folder may not be opened (only when run from source with Python 3.13 or older). And where the app, the README and the guide ask for `crash.log`, they now say to take players' names and your own folders out of it first, since anyone can read a GitHub issue

## [0.85.0] - 2026-12-30

### Added
- **Who exploded with Taleria's Deluge** (#605): in a fight with Tideborn Taleria the `ⓘ` after a player's name now says when Deluge exploded on them near others, how many it hit and how many died of it. The log never says whose explosion a hit is from, so the app works it out from where everybody stood, and names nobody when it could be one of two. The fight replay shows each explosion as a blue circle on the ground, 19 m each way, with the player's name, for 10 seconds. It is in the app's own window only, not in what you copy for others

### Fixed
- **The app no longer sits at "Starting…" when it cannot read the log** (#488): if something in the app itself failed as it began, over a setting mistyped in `config.json` for example, no fight was listed, and the window said only "Starting…" and "No log file". Now the window says that the log is not being read, what to do about it, and where `config.json` and `crash.log` are, the file to attach to a bug report; a red ⚠ line in the status bar names the fault. A size for automatic archiving that is not a number no longer keeps the fights from being listed: only the archive is left out, and the ⚠ line says so. **Archive now** says so too when it fails this way

## [0.84.1] - 2026-12-30

### Fixed
- **A problem with the split folder no longer keeps your fights from being listed** (#608, #488): with split logs on, one zip in the split folder with a certain kind of damage, or a split folder that could not be made (on a drive that is not plugged in, for example), stopped the app from reading the log. It listed no fights, and the status bar said only "No log file". Now such a zip is left out, and when the folder cannot be used, the fights are listed and a red ⚠ line in the status bar says that no split logs are written, and why. The same kind of zip also stopped the tidying of old split logs
- **Names stay readable when Windows changes between light and dark** (#609): with a fight open, a change of theme left the player names in the old theme's text colour, white on white after a change to light. It did so on the Fight, Deaths, Healing and Instance tabs, on several pages of the player window, and for the *Group* line in the DPS graph's legend, until the page was drawn again. Every page now follows the change

## [0.84.0] - 2026-12-30

### Added
- **What tanks and healers add to the group's damage** (#576): a player's window has a new tab, **Credited DPS** (Alt+S). For a tank or a healer in a boss fight it says how much of the group's damage to the bosses their sets and skills brought, with a row for each: how much of the damage it covered, its credit, and how much less the others would have dealt without it. Sets the app has no value for are named with the reason. A damage dealer's tab says that only tanks and healers are credited so far. [A guide](https://github.com/brainsnorkel/eso-live-encounterlog-sets-abilities/blob/main/docs/credited-dps.md) works one hit out step by step and says how to read the list and what it cannot tell you
- **The buff timeline beside the DPS graph** (#599): choose **Buff timeline above** or **Buff timeline below** next to **Show** on the DPS graph tab, and the fight's buffs and debuffs stand over or under the chart on the same time axis, with the crosshair running through both. So you can see whether a burst landed in an Off-Balance, Major Vulnerability or Major Force window, and which windows went by without one. **Rows** picks the rows to show there; the five that are up nearly all the time are left out at first. It is off until you turn it on, and your choice is kept

### Fixed
- **Score banner: `banner.log` no longer names the Windows user** (#577): when the text recognition could not start, or Windows PowerShell ended with an error about a file, the line in `banner.log` and in the status bar could hold a path such as `C:\Users\<your name>\…`, and `banner.log` is what you are asked to attach to an issue. Paths are now left out of these errors, whether **Hide names** is on or off, and are taken out of the lines that the file already holds when the app starts. If you attached one to an issue before this, look for your name in it. And when the temporary folder is missing, the capture now says so. It said nothing, and no banner was captured until the app was started again
- **Open log for review: a damaged zip says that it is damaged** (#578): a zip whose list of files was damaged, or that was cut short by a download or a copy that stopped, did nothing at all when it was opened, or was read as a plain log, and the app said that it had no finished fights. Now a message says that the zip is damaged or not complete. One kind of damage also ended **Build from split logs** at the first such zip in the split folder: it is now left out, and the rest is read. When a log cannot be read, the status bar no longer goes on saying "Loading …"
- **A player with Oakensoul Ring gets the penetration and critical damage of the bar they use** (#585): the ring stops them from swapping weapons, but the app always took the front bar, so a player on the back bar could be shown up to 1,638 effective penetration too much or 3,720 too little. This corrects the `p:` and `cd:` figures on their row, the *Pen and crit* tab and the *Crit damage* row's share of damage at the cap. The tab now lists only what is on the bar they use, and says which bar that is. In the maintainer's logs of 2026 the effective figures of 5 of the 278 ring wearers (each counted once a log) change
- **Crusher from a player with Oakensoul Ring counts at the value of the glyph on the bar they use** (#585): with a Crushing glyph on both bars, the stronger one was taken, whichever bar it was on. The build issue about a tank's Crusher and the group's about a Crusher that is not Infused go by the same bar

## [0.83.0] - 2026-12-30

### Added
- **The fight replay shows who is in the portal** (#568): in Z'Maja's and Nahviintaas' fights a player in the portal has a violet pool under their mark, and the table says `in the portal`. The enemies they fight in there have it too, when a player in the log hits them, and players inside and outside no longer share a box

## [0.82.0] - 2026-12-30

### Changed
- **Replay fight has a play button and opens at the start of the fight** (#591): it opened at the first death before. It still opens paused, `◀`, `▶` and **Fights** in the replay window open a fight at its start too, and **Replay here** beside a death still opens at that death

### Fixed
- **Possible build issues: the small print grows with the text** (#581): in the pop-ups of a player's and of the group's build issues, the ESO-Hub links and the names of the players had one size at every text size. At 200% they were less than half as big as the text over them. Now they grow and shrink with it
- **Buff timeline: a click on the Pearlescent Ward row no longer freezes the app** (#582): when two players wear the set, its row has thousands of short stretches, and the time that only one of them kept it up took far too long to work out. In a fight of 11 minutes the app stood still for 5 seconds as the pop-up opened, and again whenever the fight was drawn anew with it open. Now it opens at once, and so does that of any other busy row, with the same figures
- **A player with Oakensoul Ring is no longer shown as a tank or a healer for what is on the bar they don't use** (#584): the ring stops them from swapping weapons, but a taunt, a pull, a shield or an ice staff on the other bar still made a tank of a player whose health was their largest pool, and a restoration staff there made a healer. The role now goes by the bar the player casts from. So do the two build issues about a tank's taunt, shield and ice staff, which now name that bar. In the maintainer's logs of 2026 this makes damage dealers of 10 of the 278 ring wearers

## [0.81.0] - 2026-12-30

### Added
- **The fight replay shows the boss's room from the game's own 3D models** (#562): for nearly every trial boss, the picture under the marks is now the real room, with its floor, rocks, walls and columns, from above and in the isometric view, in place of the coarse grey map. It stays sharp as you zoom in. Walls that would hide the fight are cut down, and a fight that uses several rooms shows them all. Lucent Citadel's hard mode has its whole path, through the mini bosses' rooms to Xoryn's chamber. With Lord Falgravn and Xalvakka the picture changes with the floor. Other fights keep the grey map, and **Show** → **Map** still turns both off

## [0.80.0] - 2026-12-30

### Added
- **Fight replay: see whose icon is whose in a stack** (#555): in the isometric view, players who stand on one spot are a heap of see-through icons. Pause the replay and rest the pointer on the heap, or on the box of its players, and a small window shows each icon whole over its player's number, says which of them have no icon, and names the player you point at. It goes when the pointer leaves them, and nothing on the picture moves

## [0.79.0] - 2026-12-30

### Added
- **A boss's pulls are counted over a whole evening of resets.** On a night with a new instance after each death, a boss pulled in two instances or more has a line under its latest pull that counts them all: `Lokkestiiz: 7 pulls in 7 instances, 2 kills, best of the others 9.3%`. Hover it for the first deaths and the killers over all those pulls. The Instance tab has the same count under the boss, and Copy session ends the evening with a paragraph of them. It works for veteran trials and arenas; the log does not tell one visit to a normal trial or a dungeon from the next

### Changed
- **Roles are icons** (#556): a shield for a tank, a cross for a healer and a sword for a DPS, in the role's colour, stand where the letters T, H and D stood in the fight table and on the Healing, Deaths and Instance tabs. Hover an icon for the role's name, and search the fight for it by that name. Copied text keeps the letters, and so do a companion and a player whose role the app does not know
- **Fight replay: players who share a box show their role and their damage shield** (#556): each player in the box is their role's icon with their number under it, the bar of their health, and right under the bar a blue line for their damage shield, which the box did not show before: as long as the bar when the shield is as large as their full health. A click anywhere on a player in the box selects them. The box is a little higher than it was
- **Fight replay: a tank's mark is a shield and a healer's a cross** (#556), in place of a square and a diamond, and hovering a mark names the role. The blue arc of a damage shield is wider and stands clear of the ring of health, so the two are easy to tell apart

### Fixed
- **Fight replay: players who stand close keep their numbers readable** (#556): the health ring and the shield arc of one no longer run through the number of the next. Only the selected player still lies over the others
- **A copied selection has the class names again** (#556): text selected on the Fight or Instance tab and copied had a blank for each class since its icon took the place of the name (#509)
- **Hide names now hides the log's folder too** (#567): it is in your Windows user's own folder, so its path gives your user name. The page before the first fight still showed the path under *Expected at*, which now reads `Documents\Elder Scrolls Online\live\Logs\Encounter.log`, and in the hover text of a file under *Recent activity*. So did some messages, such as *No completed fights found in* and *Could not read*, the *Parsing* line for a zip with several logs, and the `⚠` warning in the status bar. With the switch on they name the file alone. Settings still shows the folders it uses
- **A pop-up of the buff timeline closes with its fight** (#569): when the next fight ended it stayed, with the old figures over the new timeline, and its **Events around** link opened the new fight at the old one's time. It now closes when another fight comes on the page, or when the fight's own figures change after its end, and the `ⓘ` pop-ups of possible build issues do too. To go on reading one, pick the earlier fight in the list and open it again
- **An open pop-up grows and shrinks with the text size** (#569): after Ctrl+= the last lines were cut off, which in the Armour and Crit damage rows' pop-ups took the link to the events with them. A row's pop-up now stays on the screen too when you click near its edge, and a pop-up that is higher than the screen scrolls, also to the link that Tab comes to
- **Esc closes a pop-up while the cursor is in the search field** (#569): it cleared the search instead, and the pop-up of a timeline row or of the release notes stayed open
- **A player with Oakensoul Ring no longer gets the `ⓘ` for a mistake on the bar they don't use** (#573): the ring stops them from swapping weapons, but Nirnhoned on an off-hand weapon, the same glyph on both weapons and Elemental Drain were pointed out on either bar, and a skill or an arena weapon on the wrong bar always on the front one. The app now sees which bar the player casts from, front or back, and judges only that one. In the maintainer's logs of 2026, 8% of ring wearers' fights had such a wrong issue, and most of those had no other

## [0.78.0] - 2026-12-29

### Added
- **Copy a player's build as a picture** (#553): **Copy as picture** (Alt+C), on the Build tab of a player's window, puts the whole page on the clipboard as one picture to paste into Discord, however far the page is scrolled. The player and the fight are at its top, the skills' names are beside their bars, the possible build issues are in it as on the page, and ESO Log Tail's name is at its foot. With Hide names on, the names are pixelated in it too

### Changed
- **About names ZeniMax Media Inc. as the holder of the game's copyright** (#564), as ZeniMax's own pages do, where it said ZeniMax Online Studios. The README says so too, and links the game's End User License Agreement and Terms of Service

### Fixed
- **Ctrl+PgDn from Boss targets only goes on into the new page** (#553): in a player's window whose fight was no longer in the fight list, changing the tab from that box left the keyboard on the row of tabs, where the arrow keys change the tab. They now scroll the new page, as they did while the fight was listed
- **Hide names no longer leaves names in an open pop-up** (#560): a pop-up of the buff timeline that was open when you pressed Ctrl+H went on showing the players' names while the window hid them. So did the group's `ⓘ` pop-up, and a hover text under the mouse, which stays up for ten seconds or more. The switch now closes them, and opened again they have the names hidden

## [0.77.1] - 2026-12-29

### Fixed
- **A new instance of the same trial has its own header in the fight list**: when your raid started again after a death, in a veteran trial or arena, the whole evening sat under one header. Each new instance now begins a group of its own, on the Instance tab, in **Copy session** and in the count of a boss's pulls in a row as well, so pulls of one boss in two instances are no longer added up. Walking back into the same instance, or logging back into it, still keeps the group. The game does not mark a new instance of a normal trial or a dungeon in the log, so two visits in a row there stay one group

## [0.77.0] - 2026-12-29

### Added
- **Fight replay: an isometric view** (#531): **Show** → **Isometric view** tilts the picture, as if seen from an angle and not from above, with north to the upper right. The map, its walls and the trails lie on the tilted ground; the marks, the names and players' custom icons stand upright on it. The icons are partly see-through there, a nearer one drawn over a farther one and the selected player's solid, and players who share one box have theirs too, so icons at 2 to 4 times their size hide less of each other and of the room. The small map stays north up and marks the slanted area the picture shows. It is off to begin with, and the choice is saved
- **Fight replay: your raid addons' markers** (#532): **Show** → **Markers** draws the markers that Elms Markers, M0R Markers, Breadcrumbs and Crutch Alerts place in the world, under the units, each addon a switch of its own. Elms Markers' and Breadcrumbs' are the ones of the character who logged the fight, M0R Markers' the set saved on this computer, and Crutch Alerts' the places that come with the addon. They are read from the game's own folders, Crutch Alerts' from the addon itself and the others as the game last saved them (at a logout or a `/reloadui`), and they follow the map as the fight moves from one to the next. An addon with no markers for the fight's zone is greyed out and its hover says why, as does the hover of **Markers** itself, which is also what a screen reader is given as that menu's description. What a screen reader reads of the picture, and **Ctrl+C**, say how many are in it and from which addon. With **Hide names** on, a label that names a player of the fight is left out. All are off to begin with, and the choice is saved

### Security
- **The Windows installer and app are now signed**: Windows names their publisher as FlatMap IT Pty Ltd, the maintainer's company, where it used to say "unknown publisher". SmartScreen may still warn about a new version until enough people have downloaded it

## [0.76.0] - 2026-12-29

### Added
- **The Damage done tab says what it did not count** (#535): a hit on the group's own Resonating Glyphic is nobody's damage, and a player who watched their area damage land on one would look for it in the tab. A line under the Targets table now names it, `Not counted: 105,000 in 3 hits on Resonating Glyphic`, for a player with such hits in the fight. It is left out with Boss targets only

## [0.75.0] - 2026-12-29

### Changed
- **Logs open about a quarter faster** (#520): reading a log for review, and reading back the current one when the app starts, had grown slower as features were added since the end of October. Most of that time is won back, and no figure changes
- **Logs with many players open faster** (#521): the time a line takes to read no longer grows with the number of players around you. A log from a busy overland zone opens about 15% faster, a trial about 6%, and no figure changes
- **The Armour row is paler in the parts of a boss fight where the group was not hitting a boss**, so that the armour left on the boss is what you see first. Time on a second boss stays as it was

## [0.74.0] - 2026-12-28

### Changed
- **The Crit damage and Armour rows of the buff timeline stand out more**: they are half as high again as the other rows, so a smaller change shows in them, and their labels are in full-strength text

### Fixed
- **Hits on the group's own Resonating Glyphic are no longer damage done** (#535): the game turns a Resonating Glyphic hostile so that the group can hit it, and the app counted those hits, 105,000 a Glyphic, as damage on an enemy. A fight with one read up to 2% higher for a trial group and up to 3% higher for a group of four, a player whose area damage caught most of them could read over 10% higher, and the Targets table had a row named Resonating Glyphic. A hit on a unit that a player owned now counts for nobody, and such a unit is not one of the fight's enemies: neither a Glyphic nor a pet that turns hostile as it expires. So the lines about a pack count one mob fewer (`on 4 of 9 mobs`, which was `of 10`), Taunt uptime on a pack reads a few points higher, and the pack's penetration a little higher. Damage on a boss, and every figure measured on a boss, are as they were
- **The score banner capture never runs for longer than about 45 seconds**: with *Capture the trial completion banner* on, a completed trial in a log whose start time was damaged into a date far in the future could set off a capture that grabbed the screen once a second until the app closed, and no later banner was captured. Such a trial now starts no capture

## [0.73.0] - 2026-12-28

### Added
- **One row for the group's critical damage** (#427): the buff timeline has a Crit damage row above Armour, which adds up what Major Force, Minor Force, Lucent Echoes, the Brittles and Elemental Catalyst gave the group's hits on the boss, second by second. A buff that only some players had counts for their share of the damage, so the row can read low while the buffs' own rows say 100%. Click it for what each source gave and how much of the damage was dealt at the cap already, with 155% as the cap of a Nightblade who has Above and Beyond. Solo fights do not have the row

### Fixed
- **The Armour row's pop-up fits the screen** (#427): its explanation was one line about 2,400 pixels long, and is now wrapped
- **A damaged line in a log costs that line, not the review or the fight** (#490): a line cut short, or holding an impossible figure, could stop a whole review, leave an app opened mid-session with none of the session's fights, or lose the live fight. Such lines are now left out and the rest of the log is read. The app says how many there were, in the status bar for the live log and in the banner of a review. No log the game wrote whole is known to hold one
- **Penetration and critical damage no longer read low when the group fights on after a fight's end** (#528): the Pen and crit tab, the `p:… cd:…` token and the timeline's Armour and Crit damage rows counted hits after the fight's logged end, and hits just before its start, as if no buff or debuff was up. One Yokeda Kai fight read 11,580 penetration from the group where it had 15,900. The hits of a fight's last part second, and those on a mob as it dies, now have the effects that were up too, so many short fights read a little higher. Uptimes are unchanged; an effect that was up only outside the fight's logged time is listed at 0% with its share of the damage

## [0.72.1] - 2026-12-21

### Fixed
- **A log that goes away for a moment no longer lists its fights twice** (#486): when the encounter log was on a network or synced folder that dropped for a moment, or was cut short and then written on, every fight of its session was listed a second time. A log back as it was is now read on from where it was; one cut short or changed is read again as it is now, and the fight list is replaced, as when Settings are saved. A log replaced by a different one is still read from its start
- **A split in a zone with a colon in its name is written whole** (#489): in Blackreach: Greymoor Caverns, Greymoor Keep: West Wing, Blackreach: Arkthzand Cavern and The Deadlands: Testing Grounds, Windows refused the split's name, so the split stayed `-temp.log` and stopped at the session's first fight. Those splits are now named `…-Blackreach-Greymoor-Caverns.log` and hold the whole session. If a split still cannot be named (another program holds it), the session goes on in its `-temp.log`, the window says why, and the name is tried again as each fight ends

## [0.72.0] - 2026-12-21

### Added
- **The game's class icon beside each player** (#509): the fight table and the Instance tab's players show each player's class as the game's own icon, in a column after the role letter, in place of the short class word (`DK`, `Sorc`). Hover an icon for the class's name, and search the fight for it by that name. The light theme draws the keyboard UI's icons and the dark theme the gamepad UI's, whichever reads better on that page. Copied text keeps the class words, and a player whose class the log does not give, or a companion, keeps the word as before

## [0.71.0] - 2026-12-15

### Added
- **What is hitting each player, in the Fight replay window** (#446): the table has **Taken**, the damage that hit each player in the last 5 seconds with what shields absorbed, and **Most from**, the ability that did most of it, with its icon and share, every ability in the hover. A healer's DPS is their HPS instead. Under the table, a panel follows the selected player: every hit and heal on them in those seconds, newest first, with who used it, what a shield absorbed and their health after it. For a dead player it is the seconds before their death, the same rows as their death recap, and their figures in the table stay there, greyed
- **Move between fights in the Fight replay window** (#452): `◀` and `▶` at the end of the bar's row open the fight before or after in the fight list (Alt+Left and Alt+Right), and **Fights** between them picks any listed fight, this instance's first (Alt+F). A fight opens where **Replay fight** opens it, and the speed, Show, the trail and the ticks stay as they were
- **Replay a whole instance in the Fight replay window** (#452): with **Fights** → **Play on into the next fight** ticked, each fight plays on into the next one at its start, the next fight's lines read ahead so there is no wait. A thin strip under the bar shows the instance's fights back to back, the fight shown and the moment marked; click it to go to any point of any fight

### Changed
- **The Fight replay window opens larger**, 1360 by 820, so the new columns show, and the small map stands beside the panel where there is room for both (#446). A window you have sized before keeps its size

### Fixed
- **A trash fight logging stopped in says so** (#474): a fight still going when logging stops, with no boss in it or a boss nobody had hit yet, used to look like a fight that ended. It now shows `Stop` in the fight list, and `Logging stopped` in its hover, on the fight, in its copy and in the player and Fight replay windows, as a boss fight does.

## [0.70.0] - 2026-12-15

### Changed
- **A buff on everyone in a solo or duo fight is no longer cross-hatched on the buff timeline** (#499): a group buff is hatched only when it reached two or fewer of the fight's players and not all of them. Companions do not count, either as people it reached or as members of the group. Clicking a hatched row now says how many of the fight's players it reached. Fights listed before this version, and fights with several players the log does not name, keep the old rule: hatched when the buff reached one or two people

## [0.69.0] - 2026-12-15

### Added
- **An Infinite Archive run shows its arcs and cycles in the fight list** (#454): a quiet line, `Arc 1 · Cycle 3`, sits above the first fight of each cycle, so a run of a hundred short fights can be read by where it was. The fight's stage is in the hover of its time and after the zone in its title, `Infinite Archive · Arc 1 · Cycle 3 · Stage 2`, and in **Copy fight**. The log has no line for these: the app counts the stages the log says ended, from the run's first line. A run that was already going when logging began has no count and is listed as before. The count stops, under a line reading `Arc and cycle not known`, where it no longer agrees with the bosses' maps, when you leave the Archive, and when logging starts again in the middle of a run
- **Fight replay: player icons at 4 times their size** (#465): **Show** → **Player icon size** has **4 times** after **3 times**

### Changed
- **The tracked-effect rules are now the only source of the buff timeline's rows** (#423): seven effects used to have rows of their own, and the rule of that name did not count for the timeline. Now the rows come in the order of your rules, buffs above debuffs, and what you move, rename, change or delete in **Settings → Tracked effects** shows on the timeline. If you deleted the rule of one of those seven, such as Major Force, its row is now gone too; **Examples…** has the rule if you want it back
- **Major Berserk and Major Vulnerability are tracked-effect rules** (#423): they had a row but no rule. Your saved rules get both lines once, and both are now in the copied fight's line of effects as well
- **A new default order for the rules** (#423): the buffs and debuffs that add the most damage in trials come first, the taunt above the debuffs. Saved rules you never edited take the new order; rules you did edit keep yours
- **A buff that reached only one or two of the group is cross-hatched for every `group` rule** (#423), not only for the effects that had rows of their own
- **The Fight replay table says what killed a player and their DPS at that moment** (#446): a dead player's State names what killed them, `Dead: Grievous Pulse`, with the time and the killer in its hover; a new DPS column gives each player's damage per second over the last 5 seconds, the DPS graph's own seconds; and the role has a picture beside its word: a shield, a cross or a sword. Shield, Ult, Magicka and Stamina are gone from the table, so at 100% text the whole table fits the window's default size. Above 150% text the role shows as its picture alone, where the table used to leave out magicka and stamina
- **A boss in the Infinite Archive is a new encounter in each cycle** (#454): a boss met again in a later cycle or in the next run no longer joins the earlier pulls' line in the fight list, on the Instance tab and in **Copy session**, and no longer takes *group went on* off an earlier fight in which the group lost sight of that boss
- **Dreadsail Reef's Lylanar and Turlassil are one fight** (#462): it is titled `Lylanar and Turlassil` every time, not after the twin that took more damage, and it is a kill only when both are down. Your earlier kills saved under either name count together. The next **Build from split logs** (Settings, Fight history) reads the logs of your earlier kills of the pair once more, to check each of them

### Fixed
- **One cast is one bar on the buff timeline** (#423): Major Breach was often drawn twice for the same cast, since the game writes it under two ids, so hovering named its caster twice and the summary counted two spans. The percentages do not change
- **Halls of Fabrication's Hunter-Killers are one fight** (#462): it is titled `Hunter-Killers Negatrix and Positrox`, whichever took more damage, and it is a kill only when both are down. A wipe with Positrox dead and Negatrix still up read as `Kill`, as 3 of 7 veteran kills in the logs checked did. Your earlier kills saved under either name count together, and **Build from split logs** (Settings, Fight history) corrects a wipe saved as a kill, as long as its log is still in your split folder
- **A twin nobody hit no longer lets a wipe read as a kill** (#462): on the twin encounters, a pull whose one twin was killed while the other, never hit, wiped the group read as `Kill`. A twin the log shows standing now counts, hit or not. Fights already in your history keep the verdict they were saved with
- **Fight replay: a big player icon is no longer cut off at the foot of a low picture** (#465): with large text, an icon at 3 times could lose a few pixels at the bottom; it now stays whole, over its player's mark where there is no room beside it

## [0.68.1] - 2026-12-15

### Fixed
- **An update that fails or is cancelled leaves the version you had** (#441): on Windows, an update stopped part-way used to leave the new program with some of the old version's data tables, and nothing said so. The installer now keeps the old version until the new one is copied in full, and puts it back if that does not happen. If a file is in use, the installer says so before it changes anything
- **A fight the game crashes in is listed** (#476): when the game stops in a fight without ending its log, as in a crash, the next session follows in the same log. The fight used to be dropped there. It is now listed as it stood at the last line written before the crash, like a fight in which you turn logging off: a boss fight says `Logging stopped`, or `Kill` or `Wipe` when the log shows one. While the app follows the log, the fight appears when the game next starts logging to it; a review of the log lists it straight away.
- **The fight replay and the player window no longer open off the screen**: when the monitor one was last on went away or got smaller while the app ran (unplugged, or a Remote Desktop session), a click on Positions or a player's name seemed to do nothing. A closed window that would come back more than half off the screens, or an open one whose title bar is out of reach, now comes up on the main window's screen, and a minimised one comes back up

## [0.68.0] - 2026-12-15

### Added
- **Fight replay: only the enemies' trails, or only the friendly ones** (#465): **Show** has two more choices. **Enemy trails only** draws the trail of every boss and add on the picture and no player's. **Friendly trails only** draws every player's and no enemy's. Either one leaves out the other side's trails even when they are ticked or selected; a ticked unit keeps its name on the picture
- **Fight replay: bigger player icons** (#465): **Show** → **Player icon size** draws the LibCustomIcons icons on the picture at 1.5, 2 or 3 times their size. The choice is saved

## [0.67.0] - 2026-12-15

### Added
- **A summary under a solo or duo fight** (#453): with one or two players, the empty space under the Fight page shows one player's largest abilities by damage done, damage taken, and healing and shields done, or, if they died, what killed them and the last hits before it. In a duo, click a name to switch players. The headings open the full pages. The summary is part of Detail view and is cut to the space the window has

## [0.66.0] - 2026-12-15

### Removed
- **The bar beside a boss pull's DPS in the fight list** (#459): it took more room than it was worth. The DPS is the last column again, boss names have more room, and the length of each fight is back in the list of the app's default window

### Fixed
- **Ossein Cage's Jynorah and Skorkhif are one fight** (#354, #382): it is titled `Jynorah and Skorkhif` every time, not after the twin that took more damage. Once the group has hit both, it is a kill only when both are down: a wipe with one of them dead could have read as `Kill`. Your earlier kills saved under either name count together, and **Build from split logs** (Settings, Fight history) corrects any wipe saved as a kill
- **A fight still going when logging stops is now listed** (#460): turning `/encounterlog` off during a fight, or reviewing a log that breaks off in one, used to lose that fight without a word. It is now listed as it stood at the log's last line. For a boss fight the list says `Stop 45%` and the fight itself `Logging stopped 45%`, because the log does not show how it ended, unless the boss had died by then (`Kill`) or half the group or more was dead (`Wipe`). A fight whose boss nobody had hit yet is listed without an ending.

## [0.65.0] - 2026-12-15

### Added
- **About says whether a newer version exists, and has a Check for updates button** (#450): until now a missing Update button could mean that nothing was newer, that the check had failed, that checks were off, or that you had skipped the version, and nothing said which. About now says which it is and when the last check was. The button checks at once, also with the automatic checks off, and a release it finds can be updated to from there
- **About's Copy details button** (#451) puts the version, the update channel, the system and the game data version on the clipboard for a bug report, with no names or folders in it. About also links to the user guide, the issue tracker and the license

### Changed
- **About fits the screen** (#451): it was 900 pixels tall at 100% text and could not scroll, so its buttons were off the bottom of a small screen, or of any at a larger text size. It is now a small window with three tabs: About, Credits and Game data. Every link in it can be reached with Tab and opened with Enter, the grey text that was hard to read is gone, and Recent changes opens over it and comes back to it

### Fixed
- **About's credits name everyone the README does** (#451): ESO Log Tool, the Pen and crit tab's calculators and UESP's set bonus texts were missing. It also said that the game's icons and art came from your own installation; they come with the app

## [0.64.1] - 2026-12-15

### Fixed
- **The app looks for a player's custom icon in the LibCustomIcons addon's own folder and nowhere else** (#390): a file name in the addon's lists that points out of that folder, or that Windows takes for a device, is now set aside by its text, before the app looks for the file, and a link in that folder is no longer followed

## [0.64.0] - 2026-12-15

### Changed
- **The app ships only the picture formats it uses** (#390): PNG, JPEG, ICO and WebP. The readers for GIF, SVG, TIFF and three more formats came along with every build and were never used

### Fixed
- **An update no longer leaves the old version's files behind** (#390): the Windows installer copied each new version over the last one and removed nothing, so files that later versions stopped shipping stayed in the app's folder for good (about 40 MB after two months of updates). It now removes them once the new version is in place. Your settings, logs and pictures are kept elsewhere and are not touched

## [0.63.0] - 2026-12-15

### Changed
- **Debuffs on the boss are measured over the time your group was hitting it** (#422): a boss is often away or cannot be hit for part of a fight, and that time used to count against Major Breach, Alkosh, the taunt and every other row on the boss. On the buff timeline it is now faded and left out of the percentage, so a gap in the full-colour part is one that mattered. Pauses of up to five seconds between hits still count. Click a row for both figures, the new one and the share of the whole fight. The copied fight and the uptimes of the boss's debuffs on the Pen and crit tab use the same time. Most of these figures go up: in veteran trials Major Breach reads 86% on average, where it read 76%, and 92% of the damage to the boss was dealt under it. The timeline's Taunt and Major Vulnerability rows also counted the adds that had them, and in a fight with a boss they no longer do, so these two can go down: in veteran trials the Taunt row reads 86% on average, where it read 89%, and the copied fight now says the same as the row. With several bosses the taunt counts each over the time the group was hitting it, so a boss hit only in passing, such as the Z'Maja who opens Cloudrest's last fight, no longer halves the figure. Group buffs, and fights without a boss, read as before
- **The fight replay shows the game's own map under the marks** (#438), in flat grey with the walls as lines. Before, it had the walls alone, and those in about one boss fight of three. Now you can see platforms, steps, paths and water, and which side of a wall is the room. The small map under the table has it too. Trials, arenas, group dungeons, the Infinite Archive and the Night Market have a grey map; a side room here and there may lack one. Elsewhere the walls are drawn as before, and with the system's high contrast on there is no grey map. A small room can still be one plain tone, because the game's map has no detail there. **Show** → **Map**, which was **Map outline**, turns it off. The app is about 2 MB larger

### Fixed
- **A name is always shown as text** (#390): a name that held `<` or `>` could be drawn as formatting in the status bar, the DPS tab and some hover texts. Such a name is now text in every window, with `‹` and `›` where the angle brackets were, and the release notes pop-up shows text and web links only
- **A player who has left is off the next fight's list** (#430): the game can be several fights late to write that a member left, and until it did the app listed them in every fight with nothing done, so a trial could show 13 players where 12 were there. They also counted as one of the group: two tanks could read as "Three tanks in the group", and four players in a dungeon as a large group, with the trial buffs at 0% on the buff timeline. The app now leaves out a member the game did not describe as the fight began, unless they joined during the fight or took part in it

## [0.62.0] - 2026-12-14

### Added
- **A small map in the Fight replay window** (#417): under the table, the walls of the whole dungeon, trial or arena, with a purple rectangle where the fight is. It changes with the map in a fight that crosses several, gives way when the table needs the room, and is not drawn where the fight fills most of the place. **Show** → **Map outline** turns it off for good
- **The room's walls in the Fight replay window** (#418): where the walls surround the fight, the picture draws them as thin grey lines under the marks, so you see who stood by which wall. That is about one boss fight in three; the others keep the plain grid. **Show** → **Map outline** turns them off together with the small map

### Fixed
- **Trails in the Fight replay window keep their width on a scaled display** (#418): with Windows' display scaling at 150% or 200% they were drawn a third or a half thinner than at 100%

## [0.61.0] - 2026-12-14

### Added
- **The outlines of the game's maps come with the app** (#416): the walls of 2,477 maps as lines, traced from the game's own map art, so that a fight can be drawn on the ground it was fought on. Nothing shows them yet: the positions window is next. The download grows by about 1.5 MB

### Fixed
- **Major Brittle shows on the buff timeline whoever applied it** (#421): the default rule followed a Warden's Tundra's Maw alone, so Major Brittle from the Nunatak set had no row. In the logs checked, that was 43 of the 463 veteran trial boss fights that had it. The rule now follows the id the game writes for the debuff itself, 145977. Rules you have saved are brought up to date when the app starts: a Major Brittle line that names only 263825 gets the new id, and the rest of the line stays as you wrote it

## [0.60.1] - 2026-12-14

### Fixed
- **A tank who casts nothing in a short fight still reads as a tank** (#287): a player's health, magicka and stamina are read from their casts, so a fight with none showed 0 for all three and guessed the role from their bars, most often a tank as a damage dealer. The fight now has the pools of their last fight in the zone. The build findings that follow from the role are right again too, such as heavy armor on a tank read as a damage dealer
- **Pen and crit: a player who drops out and comes back during a fight keeps their buffs** (#374): the buffs they gained after they came back were left out, so their `p:` and `cd:` read too low for the rest of that fight. A debuff they cast before and after is now listed once, with its uptime from both
- **A boss that is several enemies of one name is killed only when all of them are**: the six Shapers of Flesh in Ossein Cage, Dreadsail Reef's Reef Guardians and the Infinite Archive's Tho'at Shards are several boss units, and the app judged the pull by the one that took the most damage. A wipe in which that one had died read as `Kill`. It now reads `Wipe 9.0%`, with what was left of all of them together, and stays in its run of pulls. In the 436 logs checked, 30 pulls of these bosses and of Symphony of Blades read as kills and were not
- **A kill finished on a boss's later form counts**: Symphony of Blades, Velidreth and Cloudrest's shades leave part way down and come back as a new unit, and a kill could read as `Left` when the group had done more damage to the first one. Nine kills in those logs were missed this way. A wipe on such a boss, Z'Maja and Nahviintaas among them, gave the health of the form that had gone, and now gives that of the one still there
- **Your earlier pulls of these bosses can be corrected**: press **Settings → Fight history → Build from split logs** once. It reads again the logs that hold your earlier pulls of the Shapers of Flesh, the Reef Guardian, the Tho'at Shards, Symphony of Blades, Velidreth and two of Cloudrest's shades, if they are still in your split folder. Another boss of this kind, or any of these with the game in another language, is corrected once the app has met it again, live or in a log the build reads

## [0.60.0] - 2026-12-14

### Added
- **A bar beside each boss pull's DPS in the fight list** (#375): the group's DPS against the best boss pull under the same header, so a strong pull stands out from a weak one without reading the figures. Only pulls with 30 seconds or more of dps time set the full length, and hovering the DPS or the bar names the pull it is measured against. In a list too narrow for everything, such as the one in the app's default window, the bar takes the length's place; the length is in the time's hover

### Fixed
- **Major Courage, Major Force and Major Slayer no longer run on after they end** (#359): the game sometimes leaves out the line that ends one of these buffs. It then read as up until the next cast, even through later fights, so a fight could show 100% for a buff nobody had. This corrects the timeline strip, the tracked effects and the possible issue "No Major Courage on the group", which a buff that ran on could hide. In 8,449 real fights, Major Courage read more than 10 points too high in 227 and Major Force in 159
- **Penetration and crit: Major Force no longer reads too high** (#359): Aggressive Horn's Major Force could count for minutes after it ended, which raised a player's average critical damage. Major Force's uptime there was more than 10 points too high in 359 of those fights
- **Tracked rules on Major Berserk no longer run on either** (#359): the example rule "Major Berserk on yourself" counts werewolf form now as well. A rule you saved from it earlier can read lower for a werewolf than before. Pick the example again in Settings to count the form
- **A wipe on twin bosses no longer reads as a kill** (#382): on Count Ryelaz and Zilyesset and on Vashai and S'kinrai, a twin that goes down while the other lives gets up again, and the app took its first death for the kill. Ten of 48 kills of these twins in the logs checked were wipes. Such a pull now reads `Wipe, Zilyesset 27%`, naming a twin that was still up, and stays in its run of pulls instead of ending it. `Kill (Zilyesset)`, and `Kill?` in the fight list, which marked these pulls in 0.58.0 and 0.59.0, are gone: a kill is a kill
- **Your earlier kills of these twins can be corrected**: press **Settings → Fight history → Build from split logs** once. It reads the logs that hold these kills again, if they are still in your split folder
- **Don't show this version again skips the version whose notes you are reading** (#395): when a newer release was found while the notes were open, the link skipped the newer one, and you were never told about it
- **An archive's progress bar comes back when an update's download ends beside it** (#395): the two share the bar, and the end of the download hid it for the rest of the archive
- **A version you skip stays skipped** (#398): on the Beta channel, skipping a second version brought the first one back, and on either channel a check running at the moment you skipped a version could offer it again straight away
- **Skipping a beta offers the release below it at the next check** (#398), when that is newer than yours and you have not skipped it too. Until now it appeared only after a restart

## [0.59.0] - 2026-12-14

### Added
- **Players' own icons** (#384): with the [LibCustomIcons](https://github.com/m00nyONE/LibCustomIcons) addon installed, a player's custom icon shows beside their name in the fight table, on the Instance tab, in the player window and in the positions window, on the map and in its table. Animated icons move; Settings → Display → **Player icons** keeps them still, turns them all off, and shows the AddOns folder the app found, which you can change. While names are hidden, only your own icon shows. The icons are read from your own copy of the addon and none come with the app. The addon is by m00nyONE and seadotarley, credited in About

### Changed
- **The fight list's lines are columns** (#375): the time a fight began, the boss or mob, how the pull ended, the `ⓘ`, the deaths, the length and the group's DPS each start at the same place on every line, so a figure can be read down the list. `☠` now counts the deaths: `☠12`. Boss pulls stand out: their names are bold, and the fights between them are grey. The time is `19:07`, and hovering it gives the date, the start and end to the second, the length and how long ago the fight ended; hovering the DPS of a boss pull gives its boss DPS
- **Long lines no longer make the fight list scroll sideways** (#375): a boss's name, or the line that sums up a boss's pulls, ends in `…` where the list is too narrow for it, and its hover has the whole. How a pull ended is short in the list, `Lost 31%` or `Wipe 34%`, with the whole in its hover, `Lost sight 31%, group went on` or `Wipe, Zilyesset 34%`; the fight itself and its copy are unchanged. A narrow list leaves the length out. Only a very narrow list, or a large text size, still scrolls sideways

### Fixed
- **A damaged update is no longer installed** (#387): the Update button on Windows now checks the installer's size and SHA-256 checksum against GitHub's before it starts it. Until now, if the connection dropped partway through the download, the app started the incomplete installer and closed. Now nothing is installed, the app stays open, and the status bar says to try again. The check comes with this version, so it protects the updates after this one
- **A version you skip while it is downloading is no longer installed** (#389): choosing *Don't show this version again* during the download only hid the button, and the app still closed and ran the installer when the file had arrived. The download now stops and nothing is installed. Turning the update check off or changing the channel stops it too, and the progress bar no longer stays on screen afterwards
- **Two downloads of an update no longer run at once** (#389): saving changed update settings during a download could bring the button back, and a second click wrote to the same file as the first
- **The purple ring on a taunt keeps pulsing**: it stopped, sometimes at its brightest, the first time the page was redrawn, which a live fight does all the time. Turning *Reduce motion* off now starts it again at once

## [0.58.0] - 2026-12-14

### Added
- **The instance's header stays in view** (#254): as you scroll the fight list, the header of the fights you are looking at is kept at the top until the next one pushes it off. Click it for the instance, as before
- **Back to live in the review banner** (#245): the line that names the log under review ends in a link back to the live session, with the mouse or with Tab and Enter. The toolbar's button is still there
- **The Pen and crit tab shows each section as a bar against the cap** (#367): one piece for each buff on the player, each of the group's debuffs on the boss and the player's own part, as long as what it gave on average over their damage. A line marks the cap and a triangle the effective figure, with how far it is short of the cap and how much went over the cap when it landed; a player can have both in one fight. Hover a piece, or move to it with Tab, for its average, its uptime and who put it there
- **How much of a player's damage landed under each buff and debuff** (#367), beside its uptime on the Pen and crit tab. The uptime is of the whole fight, so a debuff that was up only while the boss could be hit reads low there and high here

### Changed
- **Fight list rows are easier to read** (#255): the boss's name stands out, *Kill* and *Wipe* have a colour as well as their word, and the figures are quieter. The date is in the block's header, `Sunspire · Veteran · 21 Oct`, and each row shows its time alone; in a block that runs past midnight every row keeps its date. Copy session and the search are as they were
- **The selected fight is easy to find** (#253): a bar and an outline around the row, in both themes and whether or not the list has the keyboard. Windows 11's own mark was fainter than the shading of every other block
- **Positions links say what they do** (#244): **Replay fight** in a fight's header opens the fight replay at the first death, or at the start when nobody died, and **Replay here** beside a death opens it at that death. Both open paused, as before
- **The first of the critical damage totals reads `Base and own`** (#367), not `Own`: it holds the 50% every character has, which the bar shows apart

### Fixed
- **Twin fights keep both bosses in their name** (#354): Count Ryelaz and Zilyesset in Lucent Citadel, and Vashai and S'kinrai in Maw of Lorkhaj, now name the fight and its pulls consistently. Earlier kills saved under either twin are compared together; wipe health still names the boss it measures.

## [0.57.0] - 2026-12-13

### Changed
- **The ESO buff paper's page and PDF use one typeface** (#335), with larger tables, so the numbers in the text look like the numbers in the tables

### Fixed
- **Two figures in the ESO buff paper, in its version 0.7** (#335). Touch of Z'en gives 1% for each damage over time effect its wearer has on the boss, up to five, so it is now counted hit by hit: about +3.3% boss DPS in the veteran trial fights that had it, and +1.4% in four-player groups. Burning, Poisoned and Hemorrhaging count among the five. Exploitation is penetration for the group, worth only what the armour debuffs leave of the boss's resistance: about +1.9% in trials, a figure that could be off by nearly half, and no longer among the priorities for four-player groups, where too few fights had it
- **Exploitation's penetration counts** (#366). Since game version 12.1 a Sorcerer's Dark Magic skill gives the whole group 2,974 Offensive Penetration for 20 seconds, and the app left it out, so a player's `p:` figure read too low in a fight that had it. It now counts for each player over the seconds they had it, and the Pen and crit tab lists it with its uptime, under Penetration. The Armour row is as it was: it shows the target's armour, and Exploitation is on the attackers
- **The Pen and crit tab says when a player dealt no damage** (#366), which is why it has no effective figure for them. Any buff or debuff in the list used to hide that line

## [0.56.0] - 2026-12-13

### Changed
- **A split log is named for the zone with most of its combat**, not the zone of its first fight: with logging left on from a few open-world fights into a trial, the file was `...-Alik'r-Desert.log` with the whole Ossein Cage run inside it. It is renamed as a fight ends, once another zone has more of the session's combat. One file still holds one logging session. The split logs you already have keep their names, except the latest session's when the app next reads it, and a name you gave a file yourself is never changed

### Fixed
- **A line the game was still writing could be read as two**: when the rest of the line arrived during the read, the app took the two halves for two lines, lost that line in its figures and wrote it broken into the split log. Rare: one line in 235 million across 436 split logs

## [0.55.0] - 2026-12-13

### Added
- **The ESO buff paper's version 0.6** (#335) measures Resonating Glyphic: in the veteran trial fights that had it, the ultimate added about +0.8% to +1.0% boss DPS, near the bottom of the order of what a group should prioritise. Few groups had it, and two people cast most of it. It also holds version 0.5.2's note on why these logs cannot yet say what Xoryn's Masterpiece is worth (#349)
- **The score banner closes its run in the fight list** (#357): once a trial's or an arena's score banner has been captured (Windows only, off until you turn it on under Settings → History), a small picture of it is shown under the run's result, as the instance's art opens the run at its header. Click it to open the saved picture. It is left out while Hide names is on, since names in a picture cannot be hidden, and with Settings → Display → Instance art and score banners off
- **Choose the score banner when the app could not confirm one**: when the banner was on screen but its score could not be read whole, the app threw its pictures away and the run had no banner. It now keeps up to four of the best for seven days. **Choose a score banner…** on the run's result shows them, with what was read in each against what the log says, and saves the one you pick

### Fixed
- **Numbers in the buff paper's text that version 0.5 left behind** (#335): about two dozen counts and factors were still version 0.4's, such as 94 effects followed where it was 107. The paper also gives a wider uncertainty: a tenth to a fifth of the figure for most effects near +2%, where it said up to a tenth, and half or more for Touch of Z'en and Exploitation. The paper's advice has not changed
- **The buff paper's PDF links to the blind test's files** (#335): the four links led to files on the author's computer, and now lead to the site
- **A finished run's result is in view** (#357): when the fight list followed the newest fight, it stopped at a run's last fight, with the result line just out of view below it. It now scrolls on to the result, as do End, Page Down and Down on the newest fight
- **Major Berserk on the timeline strip ends when the buff does** (#358): since 0.54.0 its bar could run on for the rest of the fight, and into later ones, when the log left out one of the two lines that end a cast. A fight could read 100% where nobody had the buff
- **A werewolf's own Major Berserk is always on the strip** (#358): werewolf form gives it for as long as the form lasts, but the row dropped it once another player's Major Berserk faded, or never showed it if theirs was up as the form began
- **The strip lists each Major Berserk and Major Vulnerability cast once** (#358): since 0.54.0 hovering the row named the same caster and receiver twice, and the *spans* in its pop-up counted double
- **The strip's Major Force row keeps the start of a long fight** (#358): where Major Force is renewed every second on the whole group, the row could begin minutes into the fight
- **Vitality is out of 24 in the three Craglorn trials**: the result of a Hel Ra Citadel, Aetherian Archive or Sanctum Ophidia run said 22/36 where the game's own score banner says 22/24
- **A reviewed log shows its runs' score banners**: opening a split log for review left out the banners already saved for its runs, so an earlier run's banner could only be opened from its folder

## [0.54.0] - 2026-12-12

### Added
- **The ESO buff paper's version 0.5 blind pass** (#344): a preregistered test of the measured-effect list, with the newly found candidates measured and reported.

### Changed
- **The ESO buff paper's version 0.5.1** (#350): its advice on Bright Harbinger now says that it is a Templar Class Mastery, which only a Templar who has kept all three Templar skill lines can take, and when it is worth taking, in trials and in four-player groups. It is no reason to bring a Templar.

### Fixed
- **An effect two players keep up at once is no longer cut short when the first copy fades** (#336): each caster's copy of a buff or debuff on a unit now counts until its own end. Before, a rule for a status effect such as Burning or Poisoned read 11 to 21% short, one for a Minor buff or debuff 1 to 7%, and the default items less than 1%. A copy whose end the log missed, as when its player was out of the logger's range, no longer reads as up through the fights after.
- **The timeline strip no longer carries an effect into later fights from a mob that died or a unit that left** (#336), nor from a mob or pet once the zone changes. It now keeps each player's copy of an effect as the tracked effects do, so one player's Major Berserk fading no longer ends the bar for another's that is still up.
- **The critical-damage cap model**: Above and Beyond holders now use their 155% cap and holder-specific measured critical damage in the value tables.
- **Three figures in the buff paper's findings**: Bright Harbinger, Calculated Defense and Standard of Might were quoted over every fight, trash included. They now read +1.1%, +0.8% and +0.5% over boss fights, as Appendix A does.

## [0.53.0] - 2026-12-06

### Changed
- **Crusher findings, as decided on #317:** a tank who carries Crusher of their own that is not Infused on the staff is now covered by another tank's or healer's Crusher as strong as an Infused one, which includes five pieces of Torug's Pact behind another trait, not by an Infused weapon only. The fight's *Crusher, but not from an Infused weapon* now stays quiet only when everyone who applied it is a tank whose own `ⓘ` already speaks of their Crusher; Crusher from anyone else is still named.

## [0.52.0] - 2026-12-06

### Added
- **Anonymous players in your group are told apart by a letter** (#308): the game logs some players with no name, and the app showed each of them as `anon`, so two in one group could not be told apart outside the fight table. An anonymous member of your group now reads `anon-a`, `anon-b` and so on, in the order the log first shows them grouped with you, everywhere a name is shown: the fight table, deaths and recaps, the Events tab, the healing pages, the DPS graph, the positions window, the Instance tab and the copied text. The letter is theirs for the logging session, so `anon-a` is the same player in the next zone and after leaving and coming back, and it is never handed to another player. One anonymous member alone stays plain `anon`; when a second joins, both read by their letters from then on. Anonymous players outside your group stay `anon`. Their companion is `anon-a's Companion`, and the role and class that follow `anon` where it could be anyone (`anon (T, DK)`) follow a lettered name too. A new logging session starts again at `a`
- **Possible group issues in veteran trials**: an `ⓘ` after a fight's title points out what the group as a whole went without, or doubled up on. In boss fights of 30 seconds or more it says when nobody had Major Courage, nobody applied Major Breach or Crusher to an enemy, or the only Crusher came from a weapon that is not Infused. In every fight it says when two or more players slot Enlivening Overflow or From the Brink, naming each holder with their procs in the fight, and when more than two players tank (more than three in veteran Cloudrest), naming the tanks. Hover it for the findings, or click it for each one with its rule and the players it names; the fight list's `ⓘ` counts them too. Normal trials and other content are not judged

### Changed
- **Damage taken lists each anonymous player who hit you as a source of their own** (#308): the sources are listed by name, so two or more anonymous members whose hits landed on you, as with Lightning Conduit in Kyne's Aegis, were one source `anon` with their damage added up. Each now has their own line, `anon-a`, `anon-b`
- **The Instance tab and a run's time dead follow an anonymous member through the instance** (#308): they were one row for each unit id, so a member who came back on a new one, or was met again in the next zone, counted as another player. With a letter they are one row, under the name their latest fight gives them
- **A tick on an anonymous member's line in the DPS graph carries into the next zone** (#308), kept by their letter for the logging session; it used to end with the instance
- **An anonymous member with a letter can be ticked in the positions window** (#308): `anon-a` has a checkbox like a named player. The tick follows them through the fights of their logging session until the app is closed, and is not saved with the others, since another night's `anon-a` is someone else. Plain `anon` still has none
- **A tank is read from their tools, not from the health pool alone** (#315): a player whose largest pool is health showed as `T` whatever they held. A damage dealer's health is often narrowly ahead of their stamina, since a group member's Minor Toughness adds a tenth to it for the whole fight, so they showed as a tank and were asked "Is this a tank?". Health as the largest pool now makes a tank only with a tank's tool: a taunt or pull on a bar, a one-hand weapon and shield or an ice staff, or a taunt of theirs logged in the session. Without one, the player is a healer if a restoration staff is on a bar, still a tank in five or more heavy armor pieces, and otherwise a DPS. Over 423 logs, 1,996 of 13,257 tank rows change: 1,583 are damage dealers and 413 healers. They are now judged as what they are, so some gain "No Minor Slayer" or the finding for two to four heavy pieces on a damage dealer. "Is this a tank?" stays for the players in a tank's armor with none of the tools, 178 rows where it was 2,165, and names the armor. The pools in the row are unchanged, and a build the log does not hold (no gear, no bars, or a main-hand weapon the app does not know) reads as before

## [0.51.1] - 2026-12-06

### Added
- **A possible build issue for a large group's ice-staff tank without Infused Crusher** (#317): Crusher takes 2,108 off the target's resistances from an Infused weapon, 1,622 from any other, and in the logs behind the rule an Infused ice staff kept it on the boss nearly twice as long. A tank of your group with an ice staff, in a fight of 30 seconds or more with five or more of the group, gets an `ⓘ` when the staff carries no Crusher, or Crusher on a staff that is not Infused, unless another tank or a healer brings Crusher (Infused Crusher, for a tank who has Crusher of their own). A tank whose Crusher is on their one-hand weapon gives the group its Crusher, so their finding only says it would do more on the staff: *Suboptimal: Crusher on the sword, not the ice staff*.
- **Build issue: an arena weapon on a bar without its skill.** A Maelstrom, Dragonstar, Blackrose Prison, Vateshran or Infinite Archive weapon whose bar holds neither the skill its bonus works through nor a morph of it (Crushing Wall without Wall of Elements, Void Bash without Power Bash) gets an ⓘ finding. The set is active only while its bar is in use, so the skill has to be on that bar; the finding says so when the skill sits on the other bar
- **The log format reference explains `DIED_COMPANION_XP`** (`docs/reference/encounterlog-format.md`): it is the companion's share of the experience for a kill, written straight after the kill's own `DIED_XP`, and is not a second death. A kill your companion took part in was already counted once, and still is: all 1,776 such lines, in 16 of 441 logs, follow the enemy's `DIED_XP`

## [0.51.0] - 2026-12-06

### Added
- **Tick the units to follow in the positions window** (#302): each row of its table starts with a checkbox, and a ticked unit has its trail in a colour of its own and its name beside its mark, whoever is selected, held still or played. Tick both tanks and the boss to watch a swap. Players and bosses have rows already; click an add on the picture to give it one, and tick that. The colours are the DPS graph's, its colour-blind set when that setting is on, and past them a trail is a double line. Ctrl+T ticks the selected unit, **Show** → **Untick everyone here** clears the fight's ticks, and the ticks are saved, by handle and by boss or add name, for the next fight and the next start

### Fixed
- **The selected row's picture in the positions window's table shows in the light theme** (#302): the installed app washes the selected row pale grey, and the unit's picture was drawn white on it

## [0.50.1] - 2026-12-06

### Fixed
- **A group member no longer drops out of a fight's table when the game writes no skill bars for them** (#279): as combat starts the game sometimes has no bars to write for a member, mostly one who was out of its sight at the pull. The table then left them out even when they fought, with their damage still in the group's total and their heals under "Other sources" on the Healing tab. They now keep the bars, gear and food an earlier fight gave and have their row in any fight they take part in. A member such a fight shows nothing of, and one the log has never described, are left out as before
- **Bone Goliath and Blood Scion no longer make a tank of a damage dealer** (#313): Bone Goliath raises max health for 22 seconds, and Blood Scion all three pools for 20, and a single cast made under one was the fight's highest reading. A necromancer damage dealer then showed as `T` with 70,000 health and was asked "Is this a tank?". Casts made while either ultimate, or a morph of it, is up on the player are now left out of their pools, so the role, the build issues that read it and the pools in the row are the player's own; a fight spent wholly in one shows the pools of their fight before it. A real tank keeps the role and shows their own health instead of the Goliath's. Over 422 logs this changes 73 rows: 56 are damage dealers again, and 54 fewer are asked whether they are a tank. A player whose health is narrowly their largest pool without the ultimate still reads as one

## [0.50.0] - 2026-12-06

### Added
- **A possible build issue that asks "Is this a tank?"**: the app reads a tank from the health pool alone, so a damage dealer or healer whose health is narrowly their largest pool shows as one. A player of your group whose largest pool is health, in a fight with two or more of the group, with no taunt or pull on either bar, no one-hand weapon and shield or ice staff on either bar, and no taunt logged this session now gets an `ⓘ` asking whether they are a tank at all. The finding ends with what else the fight says about them: a restoration staff (more likely a healer), or their share of the group's damage (more likely a damage dealer above half an equal share; at half or under, the fight does not settle it). A player the "tank with no taunt or pull" rule already flags is not asked about, nor is a player fighting alone or outside your group

### Changed
- **Open log for review lists the ten newest split logs** (#300): the toolbar button opens a menu of them, newest session first, each with its zone and difficulty and when it was played, so last night's run is one click away instead of a search through the split folder by file name. **Open log file…**, at the foot of the menu, opens the file dialog as before, for anything older, an archive or a file from elsewhere. Ctrl+O opens the menu from the keyboard, which could not reach the button before.
- **Copy session and Copy this instance no longer name the players longest dead** (#301): under a boss pulled two times or more, the recap gave the first deaths, the killers and a `Most time dead:` line naming three players. A recap is posted to a channel, the wrong place to call players out, so that line is gone, as build issues were already only a count. Hover the pulls' row in the list, or open the Instance tab, to see who was dead longest.

### Fixed
- **The file dialog for a review opens in the split folder** (#300): with a split folder set in Settings, it opened in the folder above it.

## [0.49.0] - 2026-12-05

### Added
- **Recent changes, from About** (#290): About has a **Recent changes…** button that lists what the newest 20 releases changed, newest first, with the version you have marked. It reads the changelog that now comes with the app, so it works offline and ends at your version. The list opens on a line for each change; **Show details** gives each in full and keeps your place in the list. An issue number opens that issue on GitHub, and a link under the list opens the full changelog there for older releases

## [0.48.0] - 2026-12-05

### Changed
- **Copy fight, Copy session and Copy this instance come in two forms, for Discord and as plain text**: pasted into Discord, a handle that is also a member's name there is a mention, and pings them. The form for Discord writes each handle as `` `@name` ``, which pings nobody, and is what the buttons, Ctrl+C and Ctrl+Shift+C now give. The plain form, the handles as they were, is under the new arrow beside **Copy fight** and **Copy session** and on Ctrl+P and Ctrl+Shift+P, and the Instance tab has a link for each form after *Copy this instance*. The status bar says which form went to the clipboard. A name **Hide names** hides is `@▒▒▒▒▒▒` in both

### Fixed
- **The score banner's picture is cut to the banner, not to the whole width that was read** (#289): with group frames, chat or an addon's panel level with the banner, their text counted as part of the title, and the picture came out as wide as the whole part of the screen the app reads (2304 px on a 3840x2160 screen, where the banner takes about 1,000), with other players' names from the group frames in it. A line now counts as the banner's only by where it lies about the game's centre line: the score's row, the title across that line, and what lies within their reach of it. What the game draws within the banner's own width is still in the picture, such as your target's frame over the stats row. Of the three grabs taken, a panel's line beside the stats row no longer makes a banner that is drawing out count as the most complete. Pictures already saved are not changed

## [0.47.2] - 2026-12-05

### Fixed
- **The first fight after you enter a zone no longer counts what came before it** (#282): that fight was counted from the moment you entered the zone, so the healing, overheal, shields, damage taken, taunts and set procs of a group buffing up and topping itself up on the way to the first pull were all in it, over the fight's own length. Over 401 logs that was a fifth of such a fight's healing and overheal at the median, and more than half of it in 111 of 459 fights. It is now counted from its start, like every other fight. Of what came before, it keeps only the group's hits on enemies in the ten seconds before the fight, as later fights always have. For those fights the `heal` figure on a row, the Healing done, Healing received and Damage taken tabs and the fight's Healing tab now read lower, mostly in overheal; their damage barely moves (4 of the 459 fights). A meal that ran out before that fight is no longer reported as running out in it.
- **The group's healing adds up when a player reconnected before a zone's first fight** (#281): what that player had healed since entering the zone was in the group's healing and on nobody's row. It was from before the fight and is no longer counted (see above), and a hit of theirs in the ten seconds before the fight is on their own row.

## [0.47.1] - 2026-12-05

### Changed
- **"first hit just before the pull"** (#213): the Damage done tab read `first hit 0.0 s before the pull` for a hit within a twentieth of a second of the fight's start, as most hits before a pull are. It now says `just before`, as a last hit a moment after the fight's end already said `just after`. A first hit on the pull's own line, or a moment after it, reads `first hit just after the pull` in place of `0.0 s after`.
- **The guide says which version a kill in your fight history was counted by** (#213): a kill keeps the figures of the version that read it, so after an update that changes how a figure is counted, a pull is for a while set against kills counted the older way. The guide also says which hits before a pull open a fight without counting in it.

### Fixed
- **A companion's hit just before the pull is on its row when its owner came back on a new unit id** (#213): the hit was in the group's damage and on no row. A zone's first fight still has that gap (#281).
- **A dead player who comes back on a new unit id between two parts of a pull is no longer taken for alive in the second** (#267): when the game cuts a pull in two, the players dead as the first part ended stay dead into the second until a line shows them up. For one who had left the log's sight and come back under a new unit id before the second part began, that was kept under the old id, where no line could show them, so they had no time dead in the second part and were not on its dead-at-the-end list. They are now dead from its start until a line shows them with health. A player who left the group while dead is no longer carried from fight to fight.
- **A dead player's corpse under a new unit id is no second death** (#267): when a dead player's unit left the log and came back under a new id, the first line that showed it at 0 health was counted as a death of its own, in a pull's second part and inside one fight alike. They are now followed on the new unit as on the old one: still dead, and up at the first line of any kind that shows them with health.

## [0.47.0] - 2026-12-05

### Added
- **A Healing tab for the fight** (#278): a sixth tab in the main window (Alt+H), after DPS graph, with the group's healing and damage shields on one page. It ranks everyone who healed or shielded a player by HPS, the healing they did a second of the fight on other players and on themselves, with the amount, their share, their overheal and the part that went to other players. Beside that is what the damage shields they cast absorbed, and the part absorbed for other players. Under the ranking are the healing by ability and the shields by ability, each with who cast it. Click a name for that player's Healing done tab
- **A damage shield's absorb is credited to whoever cast the shield** (#278). The log names only the attacker and the shield on the hit a shield stops, so the caster is read from the line that put the shield on the player. Over 101 split logs that named a caster for all but 0.02% of what shields absorbed on players. What a shield absorbs has columns of its own and is never added to the healing

### Changed
- **Healing done counts a player's heals on themselves** (#275), as Combat Metrics' healing out does. It was the healing that landed on other players alone. A healer's `heal 4.1k · 46%` on their row now reads higher, by about an eighth in a trial and a third in a dungeon, and their share reads lower, since the group's total counts everyone's heals on themselves too (close to a third of a trial group's healing). The same rows show the figure as before: every row marked **H**, and any other with a tenth of the group's healing to other players, so a tank or a DPS who mostly healed themselves gets none. Fought alone, your row shows it without a share, `heal 630`. Hover the figure, or a name, for the two parts, to others and on themselves.
- **The Healing done tab lists every heal, the player's own included** (#275): each ability's row is all its heals (a healer's Combat Prayer or Echoing Vigor lands on the healer too, and that part was left out), the player is among the **Players healed**, marked `own`, and the two parts are under the headline. A tank's, a DPS's and a solo player's tab now says what they healed themselves with; for seven DPS in ten in a trial it read `This player healed nobody else in this fight.` A heal is a player's own when the log names them as its source, so a synergy they took, a potion and a lifesteal effect count as theirs. The role letter is still guessed from healing to other players, so no role changes.
- **Dependency floor**: `PySide6-Essentials` 6.12.1 or newer, which closes six more Qt advisories, none in code the app reaches. It changes nothing in a build: the releases have shipped 6.12.1 since it came out

## [0.46.2] - 2026-12-05

### Fixed
- **A window over part of the score banner is no longer in the saved picture** (#266): when another window lay over part of the banner (the corner of a browser, ESO Log Tail's own window), the picture kept that window's content beside the banner. The picture is now cut down to the part of the banner no other window covers, and the status bar and `banner.log` say that it was cut. Of the three grabs taken, one that shows the whole banner is kept before one a window took part of. A window that cannot be cut out without losing the score itself stays in the picture, and the status bar says so. An overlay that draws over the game and lets clicks through cannot be told from the game and stays in the picture

### Security
- **`banner.log` no longer keeps text read from other programs' windows** (#268): the capture reads part of the screen, and whatever window lay there (a browser, a chat program) was read too, so lines of its text that held a digit went into `banner.log`, a file the guide asks for on public issues. A line's text is now kept only when it was read in the game's window or in a window of ESO Log Tail's own, with no other program's window over any part of the line; lines read in any other window, or in a grab taken while the windows were changing, are only counted. A `banner.log` from an earlier version may hold such text, so the updated app clears it when it starts. If you posted that file anywhere before this version, check it for text you would not want public

## [0.46.1] - 2026-12-04

### Fixed
- **Time dead ends when any line shows the player up again** (#223): it ended only at the first hit or heal that showed the player with health. A resurrection, or a player's own revive, usually shows first on an effect, a cast or a regeneration tick, so time dead often ran on past it, and a player resurrected before a fight ended could still count as dead at its end. It now ends at the first line of any kind that shows you or someone in your group with health, a second or more after the death. A corpse's own healing and regeneration ticks still end nothing. A player who got up by their own revive (the death dialog's, on the spot, which players use once a wipe or a kill has decided the fight) is up again for their time dead, but for the kill or wipe verdict still counts as dead at the fight's end until a hit or a heal shows them back in it, as before; on the Deaths tab their last death no longer reads *to the end*. Over 401 split logs (9,348 fights), a player's time dead in a fight is shorter 5,272 times, by under a second at the median and by 10 seconds or more 162 times, and no death count changes. 33 fights end with a different number of players dead, and 2 verdicts change: two Wipes read Lost sight, where a player resurrected before the end left fewer than half the group dead.
- **A player up again between two fights is no longer back from the dead in the second** (#223): the Events tab listed *Back · dead since before the pull* a moment into a fight for players who died in the fight before it and were up again before it began. Over 401 split logs the 5,876 such rows become 117. In a pull the game cut in two, such a player is no longer counted dead in the second part until a hit shows them, unless they got up by their own revive and have not been seen in the fight since.
- **The score banner is taken from the game's window, not from ESO Log Tail's own** (#261): with the app on a second monitor, the capture read the run's score off the app's own result line and saved a picture of that monitor. It now finds the game's window, reads only the monitor the game is on, and counts the score only where the game is the window on top, so the app's window and other programs never count. With the game in a window, the part read and the crop follow the window instead of the screen's centre, and the window is looked for again every second, so a game that is restored, moved or put on the other monitor while the banner is awaited is read where it is. A grab taken while a window over the game was opening, closing or moving is not counted. When the game has no window on screen, nothing is saved and no other monitor is read; the status bar and `banner.log` say so. `banner.log` now names the game's window as found, and says when the score was read in another window or while the windows over the game were changing

## [0.46.0] - 2026-11-21

### Added
- **A trial's or an arena's art on its header and its page** (#249): in the fight list, the header of a group fought in a trial or an arena is a little taller and carries a strip of the game's loading-screen painting for that instance after its name, and the same painting runs across the top of the Instance tab. All fourteen trials and the five arenas have one; a dungeon, the open world, and a trial newer than the app keep the plain header. The art sits beside the name, never under the fights' text, says nothing to a screen reader, and is off while the system asks for high contrast. It is on by default, after an update as on a new install; Settings → Display → *Instance art* turns it off

## [0.45.0] - 2026-11-21

### Added
- **Major Breach on the boss is a default tracked effect** (#243), expected in groups of two or more like the taunt: a fight where nobody applied it shows a dark red `0%` row, and a fight where someone did shows its uptime as usual. Major Breach takes 5,948 off the target's resistances, and in the logs behind the change it was on the boss in 98% of trial boss fights and 95% of dungeon ones. Minor Breach is in the Examples list.
- **A possible build issue when no tank applied Major Breach** (#243): in a group fight of 30 seconds or more where no tank put Major Breach on an enemy, each tank's `ⓘ` says so, and whether a healer or a damage dealer applied it instead. One tank applying it is enough, so a trial's second tank is not flagged for leaving it to the first.
- **Trails in the positions window** (#246): a line through the places the selected player has been, over the last 10 seconds when the window opens, so a death's Positions link shows where they came from. **Show** picks 10 s, 30 s, the whole fight so far or none, and **Every player** adds a thinner grey line for each numbered player. The line is widest at the mark and narrows towards its oldest end. It is dashed where the log said nothing of the player for over a second, and dotted after five seconds or where a portal or teleport moved them in an instant: straight lines, not the way they went.
- **Zoom and pan in the positions window** (#241): the mouse wheel zooms at the pointer, a drag on the picture moves it, and **−**, **+** and **Fit** in the picture's corner do the same from the keyboard. Zooming in spreads out players drawn as one box. A double-click on the picture fits it again.

### Changed
- **Saved tracked-effect rules gain Major Breach and Elemental Catalyst** (#243) when they have no line of that name, once, at the next start. Elemental Catalyst became a default in 0.13.3 but only reached fresh installs. A line of that name you wrote or commented out is left as it is, and rules with nothing in them stay empty. A Catalyst line you deleted comes back this once, since saved rules cannot tell a deleted line from one they never had; delete it again and it stays gone.
- **The positions window fits the fight, not the run-in** (#241): the picture is fitted to where the group fought, leaving out the ten seconds before the pull, which made short pulls such as Halls of Fabrication's Reducer and Reactor up to five times too wide. In a fight that crosses its room, such as Xoryn's, the picture follows the group instead of drawing the whole route in a corner.
- **Healing received lists each skill once** (follows #242): a skill the game writes under more than one id, such as Radiating Regeneration or Budding Seeds' heal and its HoT, showed as two rows of the same name under a healer, with nothing to tell them apart. It is now one row, its healing, hits and overheal added up, and **Kind** gives the mix (`HoT 70% · direct 30%`), as on the Healing done tab.

### Fixed
- **A split log is closed when logging stops** (#225): the app read the line the game writes at the end of a log, `END_LOG`, under the wrong name, so nothing it does when a log ends had ever run. A session's split file is now closed at that line, so it is complete as soon as you stop logging, rather than when the next session began or the app was closed. The game writes nothing between the end of one log and the start of the next, so no line is lost.
- **A death at the very end of a log is counted** (#225): a player who had been at 0 health for a second when the log ended, with no line after it, now has the death counted, as one earlier in the log does (#221). It is rare: over 419 split logs it happened once, in a fight still under way when the log ended, which the app does not list, so no fight in them changes.
- **A player's area skills count as area from their first hit** (#237): the released app never found its table of which player skills strike an area, so the player window's Damage done tab counted an area skill as single target until one of its casts had struck two enemies. Every release since 0.15.0 had this; running from source did not.

## [0.44.0] - 2026-11-21

### Added
- **A healer's healing on their row, and a Healing done tab** (#242): a healer's row in the fight pane now reads `heal 4.1k · 46%` under the shares, their healing to others a second of the fight and their share of the group's, on every row marked H and on any other row with a tenth or more of the group's healing to others (an off-healer, or a healer the role guess reads as a tank). Hover it for the total; click it for the player window's new Healing done tab (Alt+L): the healing to others by ability, one row per skill however many ids the game writes it under, with hits, overheal and HoT or direct, then the players healed. **Copy fight** adds the token as `heal 4.1k (46%)`.

### Changed
- **Borrowed skill lines are named in full** beside the class: `DK +Dawn's Wrath` rather than `DK +Dawn`, `Sorc +Herald of the Tome +Animal Companions` rather than `Sorc +Herald +Animal`. A first word alone, such as `Dark`, `Green` or `Living`, did not say which line was meant. The fight pane, the player window's tabs and the fight list's ⓘ hover all show the full names, and a narrow window wraps between two lines rather than inside a name.

## [0.43.0] - 2026-11-12

### Added
- **One player's actions on the Events tab** (#214): **Who**, at the start of the tab's bar, picks one of the fight's players, and the table lists every cast they began, in order: its bar slot, a light attack just before it, the ability, its target, how long it lasted when the log wrote its end, and the seconds since the skill before. Between the casts come their deaths and returns, the hits they took of 30% of their health or more, the bosses' casts at them and the taunt swaps they were in, with the bosses' health, map changes and boss deaths as grey context rows. For your own character, rows also say where you had no cast going for 3 seconds or more while alive. **More** shows light attacks and weapon swaps as rows of their own, or hides the context. The player stays picked as the fights change, and **This player's actions** in a player's window opens the tab on them.
- **From an event to the DPS graph, and back** (#214): Ctrl+G on a row of the Events tab, or **On the DPS graph** under the table, opens the DPS graph with that moment marked. A double-click on the graph, **Events around** in the buff strip's pop-up and **Events** on a death in a player's Deaths tab each open the Events tab on the ten seconds either side of their moment, and **Show** there can keep to the 10 or 30 seconds around the selected row.
- **The positions window plays a fight back** (#232): **Play**, beside the bar under the picture, runs the fight on from the moment shown at 1x to 5x the fight's pace (Space in the table or on the bar plays or pauses; Ctrl+, and Ctrl+. go slower and faster) and stops at the fight's end. While it plays, a mark glides between two places the log gave for it at most a second apart; paused, every mark stands where the log last put it, exactly as before. The table and what a screen reader reads follow once a second while it plays, and nothing moves until you press Play.

## [0.42.0] - 2026-11-12

### Added
- **An Events tab tells the fight in order** (#214): a fifth tab after Deaths (Alt+V) lists the fight's notable events as a table, one row each, with a line summing the fight up. At first it shows the deaths and returns from the dead, the bosses' casts and health, the big hits on the group, the taunt swaps and the fight's phases; **More** adds a boss's casts at its tank, its auto-attacks and the hits of 30 to 49% of a player's health, and **Show** picks the whole fight or its last 60 seconds. The search filters the rows and counts them, Enter or a double-click on a death's row opens that death's recap, and Hide names hides the other players there too

### Changed
- **The search shrinks to a Find button at large text** (#214): where the tab bar leaves the search too little room, a Find button takes its place in the tab bar's corner, and the field opens on a row above the tabs only while you search (the button or Ctrl+F opens it; Esc on the empty field, or leaving it empty, closes it), so no tab loses that row's height

## [0.41.0] - 2026-11-12

### Added
- **Where everyone stood at a death** (#214): the time on each row of the Deaths tab, and **Positions** on each death in a player's window and at the end of the fight's header, open a new window with the fight held still at that moment, seen from above. The players are numbered marks shaped by their role, with a ring for their health, beside the bosses and the adds, and a table lists each one's health, shield, magicka, stamina and ultimate, which a screen reader can read (above 150% text it leaves out magicka and stamina and gives health as a share, to fit; Ctrl+C copies them all). Step a second at a time (a tenth with Shift), go from death to death, or click the bar for any moment. Pets, companions and other units are a click away in **Show**. The app reads the fight's lines from the log again to draw it, from the session's split log, the live log or an archive, and says so when they are no longer on disk
- **The death recap shows the player's own casts** (#214): each skill, light or heavy attack, swap, dodge, synergy and potion begun in the recap's seconds sits among the hits and heals, at its time, marked `Cast`, so the table shows what the player was pressing as the damage came in

### Fixed
- **A log line the game is still writing is read once it is whole** (#214): the app now reads the log as bytes and leaves a half-written last line for its next read. Before, it read the two halves as two broken lines, which could lose a hit or, in a test, a whole fight. No such broken line turned up in 411 split logs, so this was rare. Starting in the middle of a session also no longer misses the session's first line when it falls on a 1 MB boundary of the search (about one start in a million)
- **Casts count presses, not procs** (#226): a synergy taken again, which the game writes under the first take's id, counts as a second cast; procs the game writes as casts over and over (Meridia's Favor, Highland Sentinel, Blood Magic) no longer count in the Other row's total or the casts per minute; and a scribed banner pressed in one fight no longer counts as cast again in each later fight it ticks through

## [0.40.0] - 2026-11-11

### Added
- **A set's bonus lines on hover** (#79): hovering a set's name on a player's gear line, on the Build tab's gear rows or in a build-issue finding shows the lines of the set the player has, numbered by the pieces each needs: someone with three pieces sees the two- and three-piece lines, not the five-piece one. Pieces are counted on the player's better bar, a set worn perfected and normal counts both, and figures that scale with level show their value at the level cap (`Adds 657 Critical Chance`). The text is UESP's and comes with the app; the click still opens the set's ESO-Hub page
- **The set behind a caster's share of a buff** (#79): the summary a click on an uptime row opens names the set after a caster's figures, `· from Spell Power Cure` or `· from Roaring Opportunist`, for the Major and Minor buffs of 24 sets. It is read from the set's own effect, which the game writes beside the buff, up at any moment of the fight, so it is per caster and fight

### Changed
- **A fight counts the group fighting on after it ended for you** (#162): when you die, or drop out of combat while the rest of the group fights on, the game ends the fight for you, and the group's hits after that were counted in no fight. Their hits on the fight's enemies now count in it, at their own times, until 3 seconds pass without one, and the fight is then brought up to date. Its time, deaths, healing and damage taken stay as the game ended it. The dps time runs to the last hit, the damage window says how long after the fight ended a player's last hit landed, and the DPS graph runs on to that hit with a dashed line where the fight ended. In a boss fight, combat beginning again while the group is still hitting an enemy it was fighting carries the same fight on, however long after: a boss pull that your deaths had cut into parts is one fight again, ending in its kill or wipe. Over 411 split logs, 186 fights take such hits, a median 0.8% of their damage and over a fifth in 18, and 39 fights are 15 boss pulls again, 8 of them Lord Falgravn's, ending in 10 kills and 5 wipes where each part read Left or Lost sight. A long mop-up after a kill lowers the group's DPS; boss DPS is unchanged.
- **A set worn partly perfected and partly normal is one entry on the gear line** (#215): `5x Slivers of the Null Arca (2 perfected)` in place of two entries that could sit far apart. The game counts the two versions together towards the set's bonuses, so the line now says what the player has. The name opens the normal version's ESO-Hub page and `2 perfected` the perfected one's, hovering either says `5 pieces: 2 perfected, 3 normal`, and Copy fight writes the same entry. Fights from before this version show it too
- **The gear line under each build card is larger** (#215): 0.85 of the pane's text size, the size of the scribed-skill line above it, up from 0.75, which was the smallest text in the app
- **A boss left all but dead is a kill while anyone in the group stands** (#221): under 0.01% of its health. Sanity's Edge's Archwizard Twelvane leaves his phase at 7 of 124 million health and writes no death line. Once the deaths below counted, his pull read as a wipe with exactly half the group dead. No other pull in 391 split logs ends that close to 0 without a kill

### Fixed
- **Build checks and penetration count a set's perfected and normal pieces together** (#215): the app counted the two versions as two sets, so a build with two perfected and three normal pieces had five pieces in the game and none complete in the app. Checked on 411 logs: of 162 player sessions that reached five pieces only with both versions counted, 158 show the set's own effect, as 3,537 of 3,594 sessions with five pieces of one version do. What changes for those players:
  - a Lucent Echoes, Xoryn's Masterpiece or Pearlescent Ward the two versions complete on both bars is no longer called complete on one bar only, and one they complete on one bar only now is;
  - a Roaring Opportunist worn in both versions is judged by the never-fires rule;
  - three pieces of a trial set across both versions count as a Minor Slayer source;
  - the Pen and crit tab reads a set's lines once at the two counts added (two perfected and two normal pieces of Ansuul's Torment give its four-piece penetration), while a perfected arena weapon's own two-piece line still needs both pieces perfected;
  - the Build tab's Pcs column shows the pair's count on the rows of both versions
- **Deaths the log writes no death line for are counted** (#221): about one player death in thirteen in fights has no `DIED` line in the log, nor a fall's `KILLED_BY_SUBZONE`. The player's health reads 0 and stays there until they are resurrected or release. The app counted none of these deaths, so they had no recap, no time dead and no part in the kill or wipe verdict. Now:
  - A player at 0 health for a second with no death line in that time died, from the first 0. Every line that shows the player counts, not only hits: many of these players were out of your combat range or in another area, as in Cloudrest's portal or Sunspire.
  - The killer is the hit that left the player at 0, or else the last hit within 3 seconds; with neither, *an unknown cause*. The recap says the death was *read from health reaching 0*.
  - Over 391 split logs (8,932 fights), 1,327 deaths are added in 606 fights, the user guide's Yandir fight among them.
  - 19 pulls that read Lost sight or Left now read Wipe. Each was followed by another pull of the same boss, or ended with every player dead
- **Time dead no longer ends at a corpse's own healing** (#221): a dead player's healing and regeneration ticks write health on the corpse, and that ended their time dead about a second after the death. In 15 fights a player's time dead now runs 5 to 45 seconds longer, to their resurrection or release
- **Hover text from the keyboard** (#79): a link Tab lands on now shows its hover text just under itself, in the fight's tabs, in a player's window and in the `ⓘ` popup; it goes when the page scrolls or changes. Until now an icon's ability name, a death's cause and every other hover in a page could only be read with the mouse

## [0.39.0] - 2026-11-09

### Changed
- **A fight counts the hits that open it** (#162): the group's first hits often land a moment before the game puts you in combat, and their damage was in no fight's figures, except in a zone's first fight. Every hit from the ten seconds before a fight's start now counts in it, damage over time included, unless the last fight had hit the same enemy or the enemy died before the start. A combat of under a second, which the game sometimes enters for a moment as a boss appears, takes none of them: they are left to the next fight. The hits keep their own times: the dps time starts at the first of them, the DPS graph puts them in its first second, and the damage window says how long before the pull a player's first hit landed. The fight's time is unchanged. Over 395 split logs, 44% of fights change: the group's DPS reads a median 1.1% lower, since its dps time grows by a median half a second, and a player whose only hit came before the start now has a DPS. Combat Metrics counts your own hits before the start too.

### Fixed
- **A Roaring Opportunist that never fires is no longer hidden by War Machine or Master Architect** (#79): the build-issue rule counted Major Slayer 93109 as Roaring Opportunist's, but the wearers of those two sets write it too; it now counts Roaring Opportunist's own 135923, which came with 93109 in every session of 395 split logs.

## [0.38.0] - 2026-11-09

### Added
- **A run's split log, a click away** (#194): the result strip of the fight that completed a trial or an arena, and the Instance tab, list the split logs that hold the run, each with *open folder*, which opens its folder with the file selected, and *copy path*, which puts its full path on the clipboard for a log site's upload dialog. A run over more than one logging session lists each session's file, the earlier one too when the app started, or Settings replayed the log, partway through the run. With Hide names on, only the file's name shows, there, in the review banner and in the status bar, since a full path names your Windows user. With split logs off, as a fresh install has them, and no split of the run in the folder, the line says where to turn them on.

## [0.37.0] - 2026-11-09

### Added
- **Each instance on a tab of its own** (#196): the Instance tab (Alt+I), beside Fight, Deaths and the DPS graph, sums up the trial, arena or dungeon run the fight on screen belongs to, its group in the fight list: when it was fought, its fights and players and the game version; the run's result with its score banner; each boss's pulls, how they ended, the kill's time and boss dps, the deaths and the best earlier kill with this roster, each pull a link to that fight; what ended the pulls; the trash; and every player's pulls, deaths, time dead and possible build issues, each name opening that player's window. **Copy this instance** copies it as Copy session writes each instance. Click a header, pull or result line in the fight list to open the tab on that instance, a pull line's at that boss.

## [0.36.0] - 2026-11-09

### Added
- **Every death of a fight on its own tab** (#196): the main window's right side is now tabs on the fight selected in the list: Fight, Deaths and the DPS graph. Deaths lists the fight's deaths in the order they came, each with the player, what killed them and from whom, and how long they stayed dead, then the killers with the bosses' share, each player's time dead and the companions' deaths. Click a name for that death on the player's Deaths tab. The header's `Deaths N` opens the tab, Alt+F and Alt+E pick the Fight and Deaths tabs, and Ctrl+PgDn and Ctrl+PgUp step through the tabs from anywhere in the window. The tab you choose stays as you pick other fights and as new ones come in.

### Changed
- **The DPS graph is a tab beside the fight** (#196): the graph that opened in a window of its own is now the main window's DPS graph tab (Alt+G), beside Fight and Deaths, on the fight selected in the list; the header's group dps figure and the toolbar's DPS graph open it. Its legend narrows with the window, a name cut short showing whole in its hover, and the lines you tick are kept by the player's handle, so they carry into the next instance, where the game numbers the players afresh.
- **The search sits in the tab bar's corner and searches the tab on screen** (#196): `Find (Ctrl+F)` is at the right of the tabs, so the fight keeps the height the search's own row took, and the count of matches is inside the field. At a large text size in a narrow window it takes a row of its own above the tabs.

## [0.35.0] - 2026-11-07

### Added
- **A player picker in the player's window** (#196): step through the fight's players without going back to the fight pane, with ◀ and ▶ or Ctrl+Up and Ctrl+Down, on the same tab. The picker lists each player with role, class and deaths, a companion under its owner, and last anyone who died in the fight without a row of their own.
- **The fight on its own line, with Show in list** (#196): a player's window names the fight it shows (`Lord Falgravn · Kyne's Aegis VET · Wipe 86% · 1:30 · 2026-10-15 19:30:07`), and Show in list selects that fight in the fight list.
- **Keys for a player's window** (#196): Alt+B, D, P, R, T, H and E open its tabs, Ctrl+PgDn and Ctrl+PgUp step through them, Alt+O switches Boss targets only on Damage done, and Esc closes the window; Enter never does. It opens with the cursor in its page, and for a screen reader each page has a name and its text begins with the fight.
- **A player's window keeps its size and place** (#196) from one start of the app to the next, no larger than nine tenths of the screen and never too narrow for its tabs at the text size in use.

### Changed
- **One window for a player, a tab for each link** (#196): the build, damage, damage taken and death recap windows are now one window with seven tabs: Build, Damage done, Pen and crit, Resources, Damage taken, Healing received and Deaths. Each link on a player's row opens it at its own tab: the name (and the `?` after a lone mastery) at Build, the DPS figure at Damage done, the `p:… cd:…` token at Pen and crit, the shield at Damage taken, the skull at Deaths. It still keeps the fight it was opened for, and a link from one tab to another changes tab in the same window. The build page is three tabs, so each mostly fits without scrolling; the kinds of damage dealt moved to Damage done, beside the damage they sort, and a death's page ends with a link to Damage taken where it repeated the whole fight's damage taken.
- **Saving new penetration and crit assumptions redraws at once** (#196): the fight pane's `p:… cd:…` figures and an open Pen and crit tab take the Champion Point stars and the cap you saved straight away, each keeping its place, where they waited for the next build window.
- **A Settings save that replays the session keeps a player's window up to date** (#196): the window goes on to the replayed copy of its fight, at the same player and tab, where it kept the fight as it was before the Save. If the replay no longer has that fight, the window keeps it and says so.

### Fixed
- **The link you reached with Tab stays in sight** (#199): after a new text size, Hide names or an update that ranks the players anew, the link you had reached with Tab kept its focus but could be scrolled out of sight, so Enter opened a link you could not see. A link you could see now stays where it was on the screen, and the page moves under it.
- **Tab and the search are not undone by a redraw** (#199): moving with Tab, or with Enter in the search, just after the fight was redrawn could be taken back by a second redraw within half a second.
- **The fight you are reading stays when Encounter.log goes away** (#199): when the log went away mid-session (Archive now deleting the original, say), the waiting page replaced the fight you were reading, and stayed after the log came back. The fight now stays, and the status bar says the log is missing.

## [0.34.1] - 2026-11-06

### Fixed
- **Saving Settings comes back to the fight you were reading** (#196): with an older fight selected, a save that replays the session (one that changes the log path, the split files, the tracked effects, the companion accrual or the death recap window) left no fight selected, and the pane's links did nothing until you picked one again. The list now selects that fight again as the replay brings it back, or the newest when it is gone, and until then the pane says the session is being replayed.
- **A review stays on the pane through a Settings replay** (#196): with a review open, a save whose replay found no fight in the live log, or no log at all, drew the Monitoring or Waiting page over the fight under review.
- **Back to live with no log waits for it** (#196): leaving a review while Encounter.log was missing and no fight was listed said `Back to live monitoring`, though there was no log to monitor. The pane now says it is waiting for the log, with where it is expected, or that the app archived and deleted it.
- **The status bar goes on saying the app archived the log** (#196): once the app had archived and deleted Encounter.log, a review or a fight on the pane turned the bar to `No log file` in red. It now reads `Waiting for Encounter.log (archived …)` in the plain colour until there is a log again.
- **Open windows keep up with their fight** (#196): a build, damage, damage taken, death recap or DPS graph window went on showing its fight as it first arrived. It now redraws when that fight changes: a death the game writes just after combat ends (the last player standing in a wipe), or a fight the game had cut in two, often as you accept a resurrection, that has now really ended. The window stays where you had scrolled it, and so does the fight pane, which went back to its top; with Hide names on, a player who joined in the fight's second part is hidden there too.
- **Redraws keep your place** (#196): the fight pane and the windows beside it, drawn again for a change to their fight, a switch between light and dark, Hide names or a new text size, keep the link you had reached with Tab, where the next Tab went back to the page's first link, and the pane's search keeps its place among the matches, where it went back to the first. A build window scrolled to its end stays there, where it could come back a few lines short; a switch between light and dark keeps the pane where you had scrolled it, where it went back to its top; and the DPS graph's legend keeps its line and scroll when Settings switches the graph to its colour-blind colours.
- **Enter on a player's ⓘ opens its popup under it** (#196): Tab to the ⓘ on the fight pane and press Enter, and the possible build issues open just under the ⓘ, where they opened at the mouse pointer, wherever that was.

## [0.34.0] - 2026-11-03

### Added
- **The pane says what the app is doing before the first fight** (#191): while the fight list is empty it reads `Monitoring Encounter.log`, and under that when `Encounter.log` was last archived, with the archive's name, size and the time its log ends. When the log is not there because the app archived it at this start and deleted it (*Delete Encounter.log after a verified archive*), the pane says `archived at …, verified and deleted, as set in Settings` in place of a bare `Waiting for Encounter.log`, and the status bar reads `Waiting for Encounter.log (archived …)` in the plain colour instead of `No log file` in red. **Recent activity** under those lines is a table of the five newest archives and the five newest split logs, each with its date, name, size and a note, under headings that count every file in the folder and their size; click a file to open it for review, as **Open log for review…** would, and click the link to fold the table away. The page is redrawn when an archive completes, and goes when the first fight is listed

## [0.33.0] - 2026-11-02

### Changed
- **Death recaps keep 3 seconds by default, and Settings goes from 1 to 10** (#133): 3 seconds covers the fall from half health in most deaths with a shorter table, and 1 second shows only the killing blow and the hits just before it. A new install starts at 3; a window already saved in your settings, usually 5, is kept, so change it in Settings → Death recaps if you want the shorter one
- **Settings on six pages** (#187): General (the log, starting with Windows, updates), Fights (death recaps, companions, penetration and crit), Tracked effects (the rules editor, given the page's height), History (the fight history and the score banner), Display (text size, colours, motion, names) and Files and splits (split logs, archiving), in a tab bar above Save and Cancel. One column of thirteen groups was 2,139 px tall, of which a 1080p screen showed 43%. The dialog opens at the size of its tallest page, whole on a 1366×768 screen at 100% text size and on 1080p at 200%, and reopens on the page it was last closed on until the app is closed. Every group keeps its title, so the guide's "Settings → …" references still hold; the guide shows one picture per page.
- **Saving with a tracked-effect rule that will not parse asks first** (#187): the dialog turns to the Tracked effects page, puts the cursor in the editor and says how many lines will be skipped, with Save and Go back. Before, the only sign was a status line under the editor, which on another page is out of sight.
- **Settings: a Save replays the session only when a setting the engine reads changed** (#187): the log path, the split files, the tracked effects, the companion accrual or the death recap window. Every other setting applies at once, at the next build window, at the next retention run or at the next start, and the fights listed stay; the status bar says which happened.
- **Settings fields at their own size** (#187): a spin box or a drop-down no longer stretches to the dialog's width; only the path fields and the text size slider do. Under the Windows 11 style at a large text size a spin box used to cut its unit off ("10 secon").
- **Settings text** (#187): shorter help under the tracked effects and the penetration and crit assumptions, with the facts in the labels; the group titles lose their parentheses, and *Automatic log archiving* says it is checked when the app starts; the same "Saving a change here replays the session" under each of the six settings it applies to; the split retention preview in the normal text colour, and only while it has something to say; the rules editor and the examples list in Consolas where it is installed.

### Fixed
- **Settings' pages take no focus** (#187): Ctrl+Tab and a click on a tab land on the page's first control, where the old scrolling column was itself the first, invisible, tab stop.
- **Settings for the keyboard and screen readers** (#187): Tab leaves the tracked-effects editor instead of inserting a tab character, so Examples… and Save can be reached from it; the zip and Recycle Bin weeks, the text size slider, the rules editor, the Force of Nature figure, the path fields and the Browse… buttons are announced by their own names rather than their group's; each help paragraph is read with its control; the Encounter.log delete warning starts with "Warning:" rather than relying on its colour.

## [0.32.0] - 2026-11-01

### Added
- **`banner.log`** (#183): each capture writes what it saw beside the settings file: when the run ended and was read, the outcome, and a line per grab with the lines of text that hold a digit. It keeps the last 50 captures and holds no pictures.

### Changed
- **Arena results show their vitality maximum** (#183): `Vitality 11/15` in Maelstrom Arena and Vateshran Hollows and `14/24` in Dragonstar Arena and Blackrose Prison, where the row used to show the points alone. Maelstrom Arena, Vateshran Hollows and Sanctum Ophidia are named when the zone is unknown.
- **The trial timer rounds to the second as the game's banner does** (#183): a run of 44:09.5 reads `44:10`, as the banner shows it, in the result row, the strip, the session recap and the copied text.
- **The score banner capture waits long enough for an arena's banner and keeps it whole** (#183): it grabs until 45 seconds after the run ended (at least 15 seconds), since an arena's banner can come 25 seconds late. Once the score is read it takes two more grabs and keeps the one with the most of the banner drawn. The crop is centred on the screen, so the revives count is no longer cut off.

## [0.31.1] - 2026-11-01

### Fixed
- **A fall into lava or off a ledge counts as a death** (#184): the log writes it as `KILLED_BY_SUBZONE` with no killer, and the app missed it, so the fight showed no death, no recap and no time dead, and a solo pull that ended in a fall read as left rather than a wipe. The recap now says the player was killed by *a fall or lava*. Pulls already in the fight history keep their old reading until it is rebuilt from the split logs (Settings → Fight history)
- **Combat with no enemy in it is no longer listed as a fight**: breaking a Brimstone Orb in Vateshran Hollows to cross the lava, running past a neutral trap or a falling hazard, or simply being held in combat added fights with no damage in them to the list. A fight now needs a hit, cast or attack between the group and an enemy in it or in the ten seconds before it began, or a player's death in it or as it ended.

## [0.31.0] - 2026-11-01

### Added
- **Kill or wipe on every boss fight** (#168): the fight list and the fight's header say how each pull ended, `Kill`, `Wipe 62%` with the boss's health left, `Left 84%` for a reset, or `Lost sight 31%` when your own death ended the fight for the log, with `group went on` once a later pull is of another boss. A kill is read from the boss's death, its health or the trial's end, never from how many players died, so a messy kill stays a kill and an ending the log did not see is never called a wipe. A pull the game cut in two when you were revived reads `Cut` and counts once. **Copy fight** adds the word to its first line
- **A boss's pulls in a row** (#168): under two or more pulls of one boss, a line sums them up, `Lord Falgravn: 13 pulls, best 48%, 9 wipes at 80 to 90%, 48s between pulls`, or `killed on pull 13`; twin bosses such as Lylanar and Turlassil count as one
- **What ended the pull** (#169): a line under the fight names the first death, what killed them and when, how many died, and on a wipe how long the pull went on after it. Hovering a boss's pulls in a row in the fight list adds the first death of each pull, the killers over every death with the share the boss dealt itself, and the three players who spent longest dead
- **Time dead** (#169): the ☠ hover says how long the player spent dead, from each death until they were back up or the fight ended, and the row adds `dead 1:32` when it was a tenth of the fight or more; **Copy fight** adds it to the player's line. **Hide names** hides the names in all of these
- **Your fight history** (#170): every boss fight is kept across sessions, kill or not, in `fights.jsonl` beside the settings, so a pull reads against your group's earlier kills of the boss: `Your Lord Falgravn kills: median 441.2k over 28, best 953.4k; with 8+ of this roster on 12.1: median 470.6k over 10. This pull: 512.3k` under the fight's header. A player's name hover adds their boss DPS in their last three kills of the boss, and a boss's pulls in a row end with the best earlier kill with this roster. **Settings → Fight history → Build from split logs** reads your split logs into it in the background, and carries on where it stopped after a Cancel. **Hide names** hides the handles in all of it
- **Copy session** (#171): a toolbar button and Ctrl+Shift+C put the whole fight list on the clipboard as a short recap for Discord, one paragraph per instance: each boss's pulls with the kill or the best pull, and what ended them (first deaths, killers, who was longest dead), the trash as a count and a time, how many players had a possible build issue, and the trial's result. The status bar says how long the copy is, since a Discord message holds 2,000 characters. **Hide names** hides the names in it
- **A second copy of a group buff set, or of a Champion Point star, that added next to nothing** (#172): two new possible build issues. One flags a player whose copy of a group buff set (Spell Power Cure, Pearlescent Ward, Lucent Echoes, Master Architect, Powerful Assault and the like) the log credited with less than 2% of the other players' time in every fight of a minute or more of the session that another wearer was in, while the other copy did reach the group: a player has such a buff from one wearer at a time. The other flags a second Enlivening Overflow whose procs were under 30% of an even share of the holders' (15% with two holders), or a second From the Brink that never procced while the other did: both stars' cooldown per player is shared by everyone who slots them. The user guide's new *Group effects and a second source* says which group effects a second source can add to and which it cannot, with the numbers behind it
- **The status bar says when the game data is behind the game** (#173): an amber line on the right, `Game 12.2, data built for 12.1: 3 unknown sets, 2 icons missing`, when the log was written by a newer game version than the app's bundled data, or names sets, armor or weapons, skill icons or set pages the data does not know. Hover it for the ids and names. It is not shown while the data is current, and About lists the game version the data was built for and the date of each table

## [0.30.0] - 2026-11-01

### Added
- **The trial score banner, captured from the screen** (#167, Windows only, off by default): with *Capture the trial completion banner* on in Settings, the fifteen seconds after a trial's END_TRIAL are grabbed once a second, the first grab on which Windows' own text recognition reads the run's final score is cropped to the banner and saved as a PNG (`Sunspire Veteran 253117 2026-11-01 2131.png` in `<log folder>\Banners`, or a folder of your choice), and the fight's result row and pane link to it, with *save as* and *copy*. Nothing is kept when the score is not seen on screen. An HDR desktop is read through Desktop Duplication and converted to sRGB by the display's SDR white level, so the picture is not washed-out.

## [0.29.0] - 2026-11-01

### Changed
- **A companion is named after its owner** everywhere in the app (#145): `@handle's Companion`, or `anon's Companion` for an owner the log gives no handle (every anonymous player's companion alike), your own companion included, instead of the name the log gave it. An anonymous player named on joining the group names their companion from then on. With **Hide names** on, only the owner's part is hidden, so your companion stays readable and another player's reads `@▒▒▒▒'s Companion`. The companion window's title is its name, and its `of <owner>` is gone
- **Who opened the fight, in a line under the table** (#159): the `*` after a player's name is gone. The line names who hit or taunted an enemy first, with which skill or effect and on which enemy, and counts the hits that land a moment before your own combat starts. When a monster went for someone before anyone hit or taunted an enemy, the line says so and still names who hit first. **Hide names** hides the handles in it, and **Copy fight** adds it

### Fixed
- **A companion gave away an anonymous player's handle** (#145): the game writes another member's companion into the log as `@handle's Companion`, also for a player it lists with neither name nor handle (`anon` in the app), so the companion's row read `↳ @handle's Companion` straight under an `anon` row, and the handle showed in the timeline strip, the penetration casters and death recaps too. In the split logs of January to October 2026, 199 handles reached the log only this way, over 117 logs; Hide names already masked them. The companion window's title also skipped Hide names

## [0.28.1] - 2026-10-31

### Changed
- **Always Logging, or Easy Stalking, to keep encounter logging on** (#156): the README, the user guide, the home page and the "Waiting for Encounter.log" message now offer two addons, one or the other but not both: [Always Logging](https://github.com/brainsnorkel/AlwaysLogging), which logs everywhere and is installed from GitHub (it is not on ESOUI or in Minion), and Easy Stalking, which logs only the content you choose. Both are thanked under About

### Fixed
- **A log path with `&` or `<` in it shows as written in "Waiting for Encounter.log"** (#156), instead of being read as markup

## [0.28.0] - 2026-10-31

### Added
- For the maintainer (#134): `scripts/release.py` makes the release commit (the version, the changelog section gathered from `changelog.d/` fragments, the design notes rebuilt) and, once its pull request is merged, tags it, pushes the tag and checks the beta it publishes. Changes now add a fragment in `changelog.d/` instead of editing `CHANGELOG.md`, and a check on every pull request asks for one (or the `no-changelog` label). `docs/design.md` is rebuilt in the release commit only, and the release job refuses a tag whose design notes lag the code
- **Hover a fight's `ⓘ` in the fight list to see who has a possible build issue** (#147): each flagged player, with the class text from their row and the title of each finding, without selecting the fight. The rest of the row shows nothing on hover, as before. Names follow **Hide names**, and a screen reader hears the mark as how many players have a finding.
- **A `?` after a single Class Mastery** (#149): a character can take two, and the log often shows one late or never. `Templar: Devout Guardian, ?` on the fight pane; hover the `?` for the class's other masteries, the likeliest first for the player's role (counted over a month of trial logs, Bastion of Light last as the log never names it), or click it for the build. The build window's mastery line and the plain-text copy say the same in words

### Changed
- **The possible-build-issues `ⓘ` is easier to spot** (#140): on the fight pane it now sits right after the player's name, beside the `*` of the first damage, instead of after the class text, and it is drawn bold with a faint glow in the link colour. Rows keep their height. The fight list, the popup and the build window keep the plain `ⓘ`
- **The build window's Damage dealt section moves above Resources** (#143): under the gear grid the window now reads Damage dealt, Penetration and Critical damage as one block about what the player did with the build, with Resources, the tallest section, last. Each cap section's *Effective* line, the figure that counts, sits in a framed row with a bar at its left edge, and the Damage dealt and Resources headings get the rule the other headings have

### Fixed
- The *damage taken and healing received* link in the build window, and the death recap's link to the same window, open the fight that window shows (#143). They opened the fight selected in the list, which moves on to each new pull while the app follows the live log
- **Necromancers' Cycle Unending shows beside the class** (#149): its effect comes from the Necromancer's pets, which the app did not credit to them, so most Necromancers showed Nothing Wasted alone
- **A mastery found later in a session fills in that session's earlier fights** (#149), so the fights of one session show the same masteries

## [0.27.0] - 2026-10-31

### Added
- For the maintainer (#134): the release job refuses a tag that is not `vX.Y.Z`, does not match the tagged commit's version, or is not on `main`; `scripts/promote_release.py` makes a beta Stable (or pulls a bad Stable release back to a draft) and lists the betas that could be; a weekly workflow opens an issue when a beta that qualifies has waited more than two weeks

### Changed
- **Releases go to Beta first** (#134): every release is now published as a beta, which the Beta channel offers at once. A beta becomes the Stable release, which the Stable channel and the home page's download buttons offer, once it has been used in real fights for a while with nothing found. The home page names a newer beta in a smaller line under the buttons. Settings → Updates no longer says that both channels get every release
- The buff timeline's Armour row label drops the word "left": `Armour 18,200 · 6,456` (#137). Hovering the label says the second figure is the armour left, averaged over time

### Fixed
- **Four more Class Masteries show beside the class**: Conservation of Energy, Share the Spoils and Nocturnal Inspiration, which the log writes only as the Magicka, Stamina or Ultimate they give, and Devout Guardian, whose shield the log calls Hold the Line. Each was checked in 103 split logs of September and October 2026: every one of these lines came from a player of the mastery's own class. Bastion of Light is the one mastery the log never names

## [0.26.0] - 2026-10-30

### Added
- **Update channels** (#134): Settings → Updates has a *Channel*, **Stable** (the default) or **Beta**. Beta offers every release as soon as it is published; Stable offers a release once it has been used in real fights for a while with nothing found. Until releases are published to Beta first, which the release workflow takes up next, both channels offer the same release. On Beta the window title ends `· beta`, and About names the channel. Moving from Beta to Stable never offers a lower version: you keep the one you have until a Stable release is newer
- **Changes since your version** in the update's ⓘ popup: a link to every change between the version you run and the one on offer, however many releases lie between

### Changed
- The update check counts a release only when its tag is exactly `vX.Y.Z`, so a data release in the same list can never be read as an app version

## [0.25.0] - 2026-10-29

### Added
- **The fight list in blocks by instance** (#129): a bold header names the zone and its difficulty, `Sunspire · Veteran`, above the fights fought there one after another, and the fight lines leave the zone out. Neighbouring blocks alternate between a plain and a faintly shaded background (worked out from the theme's own colours). A new block starts in another zone or difficulty, or at the first fight after a completed run even in the same trial; walking back in after a wipe keeps the block
- **A trial's result** (#129): under the fight that completed a trial or an arena, a line gives the run's result as the game scored it, `✓ Sunspire vet · Vitality 35/36 · 253,117 · 22:31`: vitality left, score and the trial timer. The same line is a strip across the top of that fight's pane, and **Copy fight** adds it. Vitality is the game's own figure from the log's `END_TRIAL` line, out of 36 in a veteran trial; an arena's maximum is not known, so it shows the points alone. Checked against 146 completed runs from January to October 2026, among them the 35/36 Sunspire run of 21 October. The header and result lines cannot be selected, and the arrow, Home, End and page keys step over them
- **A companion's ultimate, casts and casts per minute** (#130): a companion's row ends `CPM 38 · Ult ×2` after its health when it cast its ultimate in the fight (Ember's Raging Storm, Mirri's Impeccable Shot, Isobel's Baneslayer, Zerith-var's Blade of the Crossing, Sharp-as-Night's Gore, Azandar's Vigorous Tentacular Eruption, Bastian's Unleashed Rage, Tanlorin's Ruinous Outburst), and the hover on its name gives each cast's time, `Raging Storm cast at 0:07 and 1:38 into the fight`. Its window shows how many times it cast each skill in the fight under the skill, its ultimate set apart at the end of the bar, and an **Other** row with its light attacks, bashes, blocks, dodges and Break Free, every cast and the casts per minute. **Copy fight** adds the CPM and the Ult mark. The ultimates are known by their ability ids, each checked against the companion that cast it in 214 logs; every ultimate-sized fall in a companion's ultimate pool in those logs was one of these casts
- **Healing to others** (#130): the hover on a player's or companion's name gives the healing they did to other players in the fight and its rate, `5,000 healing to others, 250 a second of the fight`, when there was some; the companion window gives it under its skills. It is the figure the role heuristic has always used: heals that landed on another player, not self-heals or overheal

### Fixed
- The user guide said a companion whose owner the log never named still counted in the group's damage; it counts nowhere

## [0.24.0] - 2026-10-28

### Changed
- **Shorter texts** (#127): the no-Minor-Slayer finding is one sentence ("No trial set at three pieces and no Oakensoul Ring, so no Minor Slayer: 5% more damage to dungeon, trial and arena monsters.") and no longer names Ossein Cage separately or lists the complete sets worn; the Resources note is two sentences. The Resources rows read **Gained over cap** and **Time at cap** instead of *Wasted at a full pool* and *Time at full*

## [0.23.0] - 2026-10-28

### Added
- **Resources in the build window** (#125): the magicka, stamina and ultimate a player spent and gained in the fight, each with its rate per second; how much of the spending went on casts and how much elsewhere (blocking, sprinting); logged gains against regeneration and unlogged gains; logged gains wasted at a full pool; the share of the fight spent on a full ultimate; and the five casts and five gains that counted most in each pool, with the group member who gave a gain (a healer's Bountiful Harvest, a Pillager's Profit). Every group member's pools are in the log, so it works for every player, not only the one who wrote the log
- **Text size** (#77): Settings → Display has a slider from 80% to 200% of the system's text, and Ctrl+=, Ctrl+- and Ctrl+0 step it from any of the app's windows. It is saved and applies to the whole app at once: the fight list, the fight pane and every window are redrawn at the new size, and the timeline strip's rows, label column and axis, the DPS graph's margins and legend, and the ability icons in every page grow with it (never shrinking below their size at 100%). Settings' helper lines and the rule editor follow it too, and Settings scrolls sideways if a line no longer fits the screen
- The bundled ability icons are the game's own 64 px rather than 40 px, so they stay sharp at a large text size or on a high-DPI screen; the icon folder grows from 15 MB to 25 MB
- **Colour-blind DPS graph** (#77): Settings → Display → *Colour-blind colours and line styles in the DPS graph*, off by default. The lines take Paul Tol's 'bright' colours, adjusted for each theme so every line stands 3:1 against the graph, and each player in turn is drawn solid, dashed, dotted or dash-dotted. The closest two colours measure 9.8 (light) and 13.1 (dark) in CIEDE2000 for normal vision and each kind of colour blindness simulated, where the default colours measure 5 and 2 for red-blindness
- **Screen readers** (#77): the fight pane and every window built like it (build, damage, damage taken, death recap) give a screen reader their text with each image read as words: an ability icon on a bar as the ability's name, the clickable glyphs as "DPS graph", "damage breakdown" and "damage taken", a hidden name as "hidden name" (Qt reads every image as an empty object otherwise). The timeline strip reads each row's label and whose effect it is, with "expected but not up" for a red row, and the DPS graph each drawn line with its dps at the end; the fight list, the search field and the fight pane are named
- The user guide has an **Accessibility** section (#77): the keys, text size, colour, colour blindness, screen readers and motion in one place, and what is not yet checked; the README lists it, and the guide's pictures are retaken with the new Display settings and colours
- **Reduce motion** (#77): Settings → Display; the ring on a taunt skill's icon stays still instead of pulsing

### Changed
- **Set names come from the game** (#79): the bundled set table takes every set's name from the installed client's own English text, committed as `data/client/set_names_en.json`, and only the set type from the LibSets workbook; the 26 hand-typed name corrections are gone. No name the app shows changes today. A set the workbook does not have yet appears under its name at once, read as a five-piece set until LibSets types it
- **`scripts/check_client_names.py`** compares every name the app bundles by id with the client after a patch: set names (the set table, the build issue rules' set lists, the penetration and critical table, the ESO-Hub link keys), class passives and mastery effects, weapon skills, the taunt, pull and Elemental Drain id lists, and poison names. It prints each name that differs and exits 1 when one does; ids the game no longer names (the old rank II to IV ids UESP keeps, 488 of them) are counted, not failed. On the Update 51 client every bundled name matches
- **Detail view is Ctrl+D, and Tab moves the focus** (#77): Tab used to toggle Detail view, so a keyboard user could not leave the fight list; Tab and Shift+Tab now move between the fight list, the search field and the fight pane, and Ctrl+D toggles Detail view from any of them, the search field included. The toolbar button's hover names the key, and the user guide lists the keys under **Keyboard**
- **Clearer colours on the light theme** (#77): the timeline strip's bars were the same pale tints in both themes and measured 1.3:1 (Major Courage) to 2.8:1 against the light window; each is now a darker shade of its hue there, 3:1 or more, and follows a live theme switch. Text under 4.5:1 is darkened a step: the link blue, the veteran and stale orange, the Trash, Legendary and Mythic gear qualities, the death recap's health colours, and Settings' grey and orange helper lines (now the theme's own muted and warning colours, in the dark theme too). A unit test pins every text colour at 4.5:1 and every bar at 3:1 against both themes

### Fixed
- **Every mythic shows on the fight pane's set row**: the row decided what was a mythic from a hand-kept list of 20 names, two of which were not set names ("Kilt" for Harpooner's Wading Kilt, "Antiquarian's Eye"), so 19 of the game's 36 mythics never showed there, among them Belharza's Band, Rourken Steamguards, Ring of the Wild Hunt and Prowler's Talisman. It now asks the set's type, as the build window already did
- The build window's Front, Back, Werewolf and Other labels no longer break a letter per line when the window is narrow or the text large

## [0.22.0] - 2026-10-28

From the speed, memory and disk review (#105).

### Added
- **Reviews run on a thread of their own** (#107): live fights keep arriving while a log opened for review loads (a live fight showed 4 s into a review that had made it wait 41 s before). **Cancel review** beside the progress bar stops it. A log over 1 GB is looked through first (a few seconds per GB) and the app offers the whole log or its last few sessions, with the time each takes: a 4.7 GB month-long log reads in about 8 minutes, its last three sessions in about one. The cut is always at a session's start, which gives exactly the fights the whole log gives; starting mid-session was measured and gave different fights
- **Lasting warnings** (#111): a red note in the status bar, kept until the problem clears, when split files cannot be written (a full disk, a removed drive) or reading the log fails poll after poll. Both were a passing status line or a diagnostic print before
- The startup replay of the current session shows its progress on the progress bar

### Changed
- **Replays are 37% faster** (#108): each log line is split once instead of three times, and event types are looked up in tables. Startup, a Settings save and a review all replay; a 390 MB trial log went from 40 to 25 seconds
- **Fight history takes 27% less memory** (#110): damage series, effect spans and repeated gear are held compactly (a trial night's history 63 → 46 MB), with every figure the same
- **Split files are written once per batch** (#109), not once per line: 72 thousand disk writes instead of 3.3 million for a 573 MB session, and the startup replay with splitting on is about a sixth quicker. A crash loses at most one second of lines, which the next start restores from the game's log
- The current session is replayed in full at startup however large it is (#107). A session over 768 MB used to get only its roster read, which could leave its early fights with the wrong companion and pet rows

### Fixed
- **Champion points** follow the log: a player seen earlier in the same log file kept the champion points first seen, and a point earned mid-session never showed (158 of 2,856 player rows in 19 split logs now show the newer figure)

## [0.21.1] - 2026-10-28

### Changed
- Healing reads **healing received** where it read "healing landed" (#102): the fight pane's shield hover, the damage taken window's header, its **Received** column under Healing received and its no-healing line, the death recap's healing star hover, and the user guide

## [0.21.0] - 2026-10-28

### Added
- **Damage taken window** (#98): a shield after every player's name on the fight pane opens the whole fight's damage taken and healing received for that player, died or not; the death recap keeps the last seconds before each death and now links to the new window from its **Damage taken this fight** block, as the build window does from its Damage dealt heading. The window leads with the figures: damage taken and the rate per second of the fight (pull to end, so two pulls compare), healing landed with the share of all healing that was overheal, what shields absorbed as a share of the damage that reached health, how many of the direct hits were blocked, and the hits dodged or missed. Then the recap's kinds bars (direct against DoT, area against single target, Martial against Magical, with the Warfare star hovers), **Damage by source** (every unit that hurt the player, bosses first, adds of one name as one row with their count, the unnamed unit for fall damage and set procs, each unit's abilities under it with damage, share, hits, largest hit, average and kind) and **Healing received** (every healer by what landed, the player's own heals marked `own`, a pet's named after its owner and marked `pet`, each healer's abilities under them, the overheal as a share per row rather than an amount, since 91 to 96% of all healing on a player is overheal in trials). Measured on three veteran trial logs (48 boss fights): a tank takes damage from a median 11 abilities and 8 units, a DPS from 7 and 6; six to eight units heal each player; bosses do 44% of the damage, adds the rest
- The engine's per-fight tally of damage taken now keeps every ability (the recap's fight block still lists its top five), the largest hit per ability, the same damage by the unit that did it, the healing by the unit that healed, and a count of every result line; nothing already shown changes (replayed on 106 fights, every existing figure identical)

### Fixed
- A fall damage row in the death recap's fight block read `fall · fall`; it reads `fall`

## [0.20.0] - 2026-10-27

### Added
- **Cast counts in the build window, and CPM on the fight pane** (#94): the fight's casts of each slotted skill in small print under its icon on the front, back and werewolf bars, and an **Other** row with light and heavy attacks, bashes, swaps, dodges, synergies, potions and Break Free, then every cast and the casts per minute; the fight pane shows `CPM 105` after `H · M · S` on each player's row, and in the plain copy. A cast is one cast track id per caster begun inside the fight, matched to a slot by id, by name or by family (Destruction Staff elements, the two Fatecarver slot ids); Fatecarver writes no `BEGIN_CAST`, so its channel effect gained on the caster counts as the cast. Checked against Combat Metrics on a Tideborn Taleria pull: every skill count equal, light attacks 66 against 67
- **The death recap window is a setting** (#95): Settings → Death recaps, 5 to 10 seconds in steps of one, 5 by default. Saving replays the session, so the fights already listed are rebuilt with the new window; each recap names the window it was recorded with

### Changed
- **The death recap window leads with the deaths** (#95): each death's table of the last 5 seconds of damage and healing now sits right under its "Killed by" line, with that death's kinds-of-damage summary under the table, and the whole fight's **Damage taken this fight** block (bars, lines and top abilities) closes the window instead of opening it. Damage over time is written `DoT` and healing over time `HoT` beside the bars, in the heal share, in the ability kind words and in the star hover text, as the Result column already wrote them; the build window's Damage dealt bars say the same

## [0.19.0] - 2026-10-27

### Fixed
- **A session split again is continued, not copied** (#85): a session's split file meets its own name when the session is split a second time (the attach replay at startup, a Settings save, which rebuilds the monitor, or a restart mid-session), and until now the two were compared by whole-file hash, which could never match (the temp file holds the lines up to the first `BEGIN_COMBAT`, the file the whole session), so the session was written out again under the next `-N`. In the maintainer's split folder 513 of 899 files were byte-identical copies, 512 of them written by the pre-GUI tool's `--read-all-then-tail` between January and April 2026, which re-split the whole log at every start, and the last by two instances of the app on one live session. Now the file on disk is the same session when it begins with the temp file's lines (an older split lacking the lines its parser rejected still matches), the temp file goes, and the existing file is continued: the lines still to come are skipped until they have passed the file's end, then appended, so a split cut short by a restart or a crash is completed (a partial last line trimmed first) and a complete one gains nothing. Only a file whose head is another session's gets the suffix. The check at the session's end compares the finished file with the folder as it is then, byte for byte, instead of a size index built at startup, which the two-instance case slipped past; a continued file is never taken for a copy
- **Two instances of the app on one split folder**: the splitter now takes a lock file in the folder (`.esolog-tail-split.lock`, holding its process id), and a second instance that finds it held by a live process writes no splits and says so in the status bar; a lock left by a crashed instance is taken over
- **Every line of a session reaches its split**: lines the parser rejects (an `END_CAST` with a cancel reason, an `OBJECT` unit) were left out, so every split was a few hundred bytes to 57 KB short of its session; they are written now
- **`scripts/dedupe_splits.py`** moves the copies already on disk to the Recycle Bin: files of one session stamp with the same size and the same bytes (whole-file SHA-256), the lowest suffix kept; a dry run lists them, `--recycle` moves them, nothing is deleted outright

## [0.18.0] - 2026-10-27

### Added
- **Zip split logs older than N weeks** (#86): a setting under Per-encounter split files, off by default (4 weeks when turned on). Shortly after startup and once a day, each old split is zipped beside itself as `<name>.log.zip`, at about a sixteenth of its size (a 573 MB Dreadsail Reef split became 35 MB). Settings shows how many splits it would zip before you save; the status bar reports each run. Age counts from the later of the session date in the name and the file's last change. The newest session's split, a `keep` folder inside the split folder, and every file that is not one of the app's splits (`Encounter.log` and its archives included) are never touched. The splitter treats a zipped split as the session's split, so it is not written out again
- **Open log for review opens zips**: a zipped split or an `Encounter-*.zip` archive is read as it stands, never unpacked to disk; a zip holding several logs asks which
- **Move split logs to the Recycle Bin when older than M weeks** (#87): off by default (52 weeks when turned on), more than N while zipping is on. Settings previews how many would go and the dates they span; saving a change that would move any asks first, listing the sessions by zone and size, every file under Show Details. On Windows a split the Recycle Bin cannot take (network or removable drive, bin set to delete at once, larger than the bin's limit) is left and reported, never deleted outright: the app checks the drive's bin settings and asks the shell to warn rather than delete, where send2trash's Windows backends delete such a file without a word. On Linux and macOS it uses send2trash, a new dependency there

### Changed
- **The Settings dialog scrolls** above fixed Save and Cancel buttons and opens no taller than the screen: it had grown taller than a 1080p screen, and Qt squeezed its wrapped help labels until lines were cut off or overlapped

### Fixed
- **Players who leave, come back, or come back on another character** (#78): a member who left stayed on the group list at 0 DPS in every later fight of the zone, a member who dropped and came back got a second row, and a member back on another character had no row in the fight they came back to while their damage was in the group total. Now a player who leaves during a fight keeps their row in it, greyed, with `left · here for 62% of the fight`, and is off the list from the next pull; the same character back in the zone stays one row, its DPS over the whole span, the time away included (as Combat Metrics counts it); another character is a new row, listed with its class and `build not in the log yet` until its next pull when the log says it is grouped with the logging player, and the old character counts as having left; an anonymous member named on joining the group takes the name; a companion follows its owner through all of it. The `Offline` placeholder the log writes while a member loads in is ignored throughout, and a monster given a departed player's unit id is no longer counted as them. Replayed over the 386 unique sessions in the maintainer's split logs, see the PR for which fights changed
- **The Warfare star links** (#73): the labels beside the kinds-of-damage bars linked to `eso-hub.com/en/champion-points/warfare/<star>`, which does not exist; ESO-Hub keeps every star at `/champion-points/star/<star>` whatever its constellation, as its star sitemap lists them, and the 19 links now go there

## [0.17.0] - 2026-10-27

### Added
- **A solo dungeon run's Misfortunes in the fight pane** (#70): in March of Sacrifices and Moon Hunter Keep solo, a line under the fight header names the Misfortunes the run was started with, `Misfortunes: Warm Welcome · Revoke of Respite · Alleviating Assault`, or reads `Misfortunes: none`; hovering a name gives the game's own description of what it does, and **Copy fight** adds the same line. They are read from the logging player's long-term effects at each pull. All five Misfortunes seen in the maintainer's logs are known: the three Moon Hunter Keep ones and, from the 2026-10-25 March of Sacrifices run (which did pick some), Weary Submission and Pulled Punches; any other solo dungeon debuff is shown by its logged name. Other zones have no such line

### Changed
- **Crux is a commented-out example** (#80): the default tracked-effect rules end with `# Crux = 184220 on self stacks`, for an Arcanist to switch on by taking the `#` off. A saved rules text that still has the Crux line as it shipped has it commented out on upgrade; a Crux line of your own is kept

## [0.16.0] - 2026-10-27

### Added
- **Companions have a row of their own** (#74): a companion that is out during a fight is listed straight under its owner, marked `↳`, with `C` for its role, its level, its own DPS, share and health, a `☠` when it died (not counted in the fight's Deaths), and in Detail view a bar of the companion skills it was seen casting this session (the log writes no companion bar or gear). Its DPS opens the damage window; its name opens a short window with its level, owner and skills. A companion that dies and is summoned again stays one row. **The owner's DPS no longer includes the companion's** by default, matching Combat Metrics, which never counts a companion as the player's; in the two solo Moon Hunter Keep runs of 2026-10-26 Isobel's share was 1 to 9%. A new box under Companions in Settings, *Count a companion's damage and healing as its owner's too*, brings the old figures back beside the companion's row (the shares then add up to more than 100%). Effect rules, expected group sizes and the penetration figures still treat a companion as a pet. The companion's window ends with the `Damage dealt` section a player's build window has (#73), over the companion's own hits

## [0.15.0] - 2026-10-27

### Added
- **The kinds of damage, in the death recap and the build window** (#73): the recap window now opens with `Damage taken this fight`, everything that reached the player's health over the fight summed by the splits the Warfare champion point stars act on, and sums each death's last five seconds the same way, above its event table: three two-colour bars, direct against over time, area against single target, Martial (physical, bleed, poison, disease) against Magical (magic, fire, frost, shock), with the amounts and percentages on either side, then the damage types behind them (`fire 64% · physical 19% · frost 17%`), Oblivion, fall and drowning damage named apart, what got through while blocking, what shields absorbed, hits avoided, the healing that landed against the overheal (direct and over time apart), and the killing blow's overkill; the fight block lists the five abilities that hurt most with their kinds and source. Each row of the event table adds its damage type (`Hit · fire`) and `area · hit 8 players` for an area hit. The build window gains a `Damage dealt` section before Penetration with the same bars over the player's damage in the fight. A side's label links to its star's ESO-Hub page (Ironclad, Enduring Resolve, Unassailable, Duelist's Rebuff, Hardy, Elemental Aegis and Preparation for damage taken; Master-at-Arms, Thaumaturge, Biting Aura, Deadly Aim, Mighty, War Mage for damage dealt; Focused Mending, Swift Renewal, Blessed, Quick Recovery, Enlivening Overflow for healing) and names every such star with the game's text on hover; the app never says which stars a player has, since the log does not carry them. Area or single target is not in the log and is read from the cast: over 87 of the maintainer's split logs (11.6 million combat lines, 6,831 player deaths) every hostile hit carried a cast id, the mechanics that kill groups (Maelstrom, Grievous Pulse, Oppressive Bolts) struck up to 12 players on one cast id and the attacks that pick one player never shared one, so a hit whose cast struck two or more units is area, an ability that did so earlier in the zone session reads as area on a lone hit, and for a player's own skills UESP's target kinds (`data/skills/ability_targets.json`, generated from the table the esobuild export caches, no new request) decide when the casts say nothing; UESP calls Oppressive Bolts "Enemy", which is why the table is never asked about a monster. Damage reaching players in those logs was 89% direct and 11% ticks, 885M Magical to 411M Martial to 44M Oblivion; shields absorbed 726M; heals landed 1.17B against 12.4B overheal; monsters never crit players. Melee against ranged is not shown (the log has no range), nor what a block or a resistance saved. Fights recorded by an older version say `Damage kinds were not recorded for this fight`
- **Hide names, for screenshots and sharing** (#72): a `Hide names` button on the toolbar, Ctrl+H, and a box under Privacy in Settings, one switch, saved whenever it flips. With it on, every player but the one writing the log has their handle and character name hidden wherever the app shows a name: the fight pane's rows and `Also died` chips, the hover texts, the build, damage and death-recap windows (title, header, the casters in the penetration section, the source of a heal), the DPS graph's legend, the timeline strip's hover and click pop-up, and the copied fight. In the pages drawn as rich text a hidden name is a pixelated word of the same length with its `@` left readable; where text is all there is it reads `@▒▒▒▒▒▒`. The pixelated word is a stand-in, not the real name blurred: pixelated or blurred text can be read back when the font and size are known, so nothing of the name goes into the picture but its length. Who is kept comes from the log's own `isLocalPlayer` flag (all 899 split logs on the maintainer's machine carry exactly one), so a reviewed log a friend wrote keeps the friend. Enemy, pet, set and ability names are never hidden. `scripts/capture_screenshots.py --hide-names` takes the guide's pictures that way, and they have been retaken
- **The character name beside the handle** (#71): the build window's title line reads `@handle · Character` (the character name was a muted fact on the line below) and its window title `Build – @handle (Character)`; hovering a handle in the fight pane shows the character name under it

## [0.14.5] - 2026-10-27

### Added
- **Armour row: what the group is hitting, second by second** (#66): the buff timeline's `Armour` row no longer goes blank where the group was not on its boss. The paler stretches read each second on whichever hostile the group hit hardest that second, the armour left on it after the group's armour debuffs, so Xoryn's seven-minute gauntlet, a dragon's flight spent on adds and the trash before a boss now show what armour the damage was meeting; the hover names the unit of the moment and says the reading is per second, and the click summary gives the pack's figures (average, lowest, share with no debuff, and the damage-weighted remainder) beside the boss's. In a fight without a boss that reading is the whole row in place of the one mob it followed, and the label's average is its own. The debuff rows and the build window's penetration figures still weigh the bosses alone; a clean boss fight gains a few paler seconds that read lower than the boss (the adds carry fewer debuffs for less time). Over the four Lucent Citadel and three Sunspire logs of #64 a Xoryn pull reads 3,200 to 6,200 left with 7 to 15% of the damaged seconds undebuffed over 130 to 210 changes of unit, and a trash fight 2,700 to 10,400 left where the one-mob row read 10,317 to 16,800. A solo dungeon's trash is drawn on its boss's 27,300 scale rather than changing the bar's scale mid-row, and the hover says its armour is 18,200. Ties go to a boss, then to the unit read the second before, so a pack of equals does not flicker
- **Survey script for the boss flag** (#67): `scripts/survey_boss_flag.py` scans a folder of encounter logs and lists every boss-flagged unit by zone with its health as a share of its fight's largest, so a new trial's Prism-like unit can be found and added to the list below

### Fixed
- **Defense Prisms, Baron Rize and Sea Adders are adds, not bosses** (#67): the game flags the five Defense Prisms and Baron Rize of Xoryn's gauntlet, and the Sea Adders of Yandir the Butcher's fight, as bosses on their `UNIT_ADDED` lines, so everything that read "boss" took them in. On a Xoryn pull the boss dps time ran from the first hit on a Prism to the end (a median 531 s of a 561 s fight over 23 pulls) and the group's boss dps divided his damage, the Baron's and the Prisms' by nearly the whole gauntlet; each player's boss share counted Prism and Baron damage; the boss-scoped rules (the taunt, Off-Balance, the Brittles, Alkosh, Z'en) were measured on every Prism, the taunt averaged over seven units; and the penetration figures weighed the Prisms' seconds. A bundled list of monster ids (`boss_units.py`) now takes the flag off those units where it is read, so every reading agrees: replayed over four Lucent Citadel and two Kyne's Aegis logs, a Xoryn pull's boss dps time is now his own 112 to 159 s instead of 561 to 623, the group's boss dps 440,000 to 625,000 instead of 188,000 to 212,000, the taunt on him 94 to 96% instead of 18 to 51%, and Yandir's boss damage drops the adders' 10%; nothing else in those logs, nor in Sunspire, Dreadsail Reef, Falkreath Hold or Moon Hunter Keep, changed. A survey over all 899 split logs on the maintainer's machine found no other flagged unit under a tenth of its fight's largest: after the Prisms (4%) and the adders (8%) the next is Baron Rize at 20%, then Spindleclutch's chain-pulled bosses at 23% and Cloudrest's Shade of Z'Maja at 40%, bosses in their own right. The Baron is on the list because the boss dps time runs from the first hit on any boss to the last (Combat Metrics' definition): with him a boss a Xoryn pull's would still have been a median 446 s. A wipe in the gauntlet before Xoryn is therefore a fight without a boss, still named after the Baron when he took the most damage; Combat Metrics counts these units as bosses, so its boss figures and this app's differ on Xoryn and Yandir pulls, by design

## [0.14.4] - 2026-10-26

### Fixed
- **Moon Hunter Keep solo** (#55): the solo Moon Hunter Keep (zone 1593, logged on 2026-10-26) is now known as a solo dungeon, so its trash reads at 18,200, Jailer Melitus and the other bosses at 27,300, and every penetration figure against them follows; until now the run read as overland, 9,100. The log also settled the open question on the Misfortunes: the three picked at the door are written as effects on the player for the whole run (Warm Welcome, Revoke of Respite, Alleviating Assault), every enemy spawns with a `Misfortune Level Three` buff, and Alleviating Assault's heal (5,100 on trash, 8,160 on a boss, at most every 3 seconds) is logged as a heal from the player to the enemy. None of them changes armour, so the figures stand under any Misfortune; the boss's logged health, 2,157,795, is the guide's figure for three Misfortunes, which is why the guide's armour figures are trusted

## [0.14.3] - 2026-10-26

### Changed
- **Updates: a toolbar button, checked every 15 minutes, no pop-up** (#56): the app now checks GitHub a few seconds after it starts and every 15 minutes after that (`update.check_interval_min` in the config file), so a release published during a raid night is noticed before the next one; until now the one check ran at startup and the offer was a modal box that took the focus from whatever was being typed. When a newer release exists an `Update to 0.15.0` button appears at the right end of the toolbar with an `ⓘ` beside it, and the window title ends with `0.15.0 available`; nothing is downloaded until the button is clicked. On Windows one click downloads the installer (progress in the status bar) and hands over to it; on Linux the button, `Get 0.15.0`, opens the release page. The `ⓘ` shows GitHub's release notes, links to the release page and the changelog, and `Don't show this version again`, the old Skip. The three dialogs (`Update available`, `Install update?`, `Could not start the installer`) are gone; a failure puts the button back with the reason in the status bar. Each repeat check is conditional (the ETag sent back as `If-None-Match`; an unchanged release is a `304` with no body, which GitHub does not count against its limit of 60 unsigned requests an hour), a rate-limit reply makes the app wait for the reset it names, and the check and the download now run on their own thread rather than the engine's, where a wedged network stalled fight updates for the 10-second timeout. The Settings box reads `Check GitHub for a newer release at startup and every 15 minutes, and show an Update button in the toolbar`; saving with it off stops the checks and hides the button

## [0.14.2] - 2026-10-26

### Changed
- **Armour row over the time the target was fought** (#64): the buff timeline's `Armour` row is now drawn and measured over the seconds the group was hitting its target, not the whole fight, so a boss reached late no longer stands as a full bar until then. Xoryn's combat starts at the Defense Prisms and runs through Baron Rize and the gauntlet: over 33 Lucent Citadel logs he was added a median 7 minutes into a median 9-minute fight, and the row read `14,500` to `16,000 left` with "77% without a debuff" where over his own two to three minutes it is `2,565` to `5,978 left` and 0 to 1%. Nothing is drawn before the first hit, after the last, or through a gap of more than five seconds between hits (a dragon in the air), and hovering the blank says why; the label's average, the lowest point and the no-debuff share are over the drawn time; the click summary names the window when it is not the whole fight and adds the remainder weighed by the damage dealt, the build window's reading, which differs from the time average by a factor of two to seven even on a clean boss fight. A boss that returns as a new unit (Nahviintaas at each landing) keeps one row, and among a trash pack's equal-damage mobs the row follows the one fought longest rather than the last to spawn. Fights recorded before this change are drawn as they were, and the boss debuff rows above the Armour row are still measured over the whole fight

## [0.14.1] - 2026-10-26

### Added
- **Build issues: no Minor Slayer in a veteran trial group** (#62): a damage dealer pulling in a veteran group of five or more with no Minor Slayer source gets the `ⓘ`. Minor Slayer is 5% more damage to dungeon, trial and arena monsters; every trial's sets grant it at three pieces, so do Ossein Cage's, and Oakensoul Ring grants it outright, so the rule looks for one of those 38 sets at three pieces on either bar, or the ring, in the gear logged at combat start, and the finding names the complete sets worn instead (`The complete sets here, Deadly Strike and Tide-Born Wildstalker, give other things`). Healers, tanks and a player who has taunted this session are not judged, nor a normal run, a group of four, or a build the log wrote with no gear. Over the 84 newest trial split logs (May to October 2026, 1,581 fights) 7% of the veteran damage-dealer player-fights and 29 of 225 characters lacked a source, against 46% in normal runs, which is why normal runs are left alone; the ring's buff is not in the log's effect list, which is why the rule reads gear

## [0.14.0] - 2026-10-26

### Added
- **The boss's armour on the buff timeline** (#55): a last row, `Armour`, draws the target's estimated armour less the group's armour debuffs on it, second by second, by height like Touch of Z'en's row: full while nothing is on the boss, dropping as Major and Minor Breach, Crusher, Roar of Alkosh and the rest land, so what is left is what each player's own penetration has to cover. The label gives the estimate and the armour left averaged over the fight (`Armour 27,300 · 15,900 left`); hovering the bar gives the figure at that moment and the debuffs behind it, hovering the label where the estimate comes from, and a click the average, the lowest point and the share of the fight with no armour debuff at all. The row follows the penetration cap in Settings when it is set to a number, and is drawn on the target the group damaged most (the mobs of a trash fight at 18,200)
- **Solo dungeons** (#55): a solo dungeon is known by its zone id (the log gives it the group dungeon's name and no difficulty, which read as overland, 9,100, until now), and its armour follows the guides: trash 18,200 like any instance, every boss 27,300 (the final boss has 36,400, which the labels say), and the game's 25,000 cap on an enemy's armour drawn as a dashed line on the row, since armour above it changes nothing until the debuffs bring it under. Every penetration figure in a solo dungeon, the row token and the build window's sections included, now reads against these. March of Sacrifices (zone 1592) is known from the 2026-10-25 log; Moon Hunter Keep's id is added once a solo run is logged
- **Build issues: Huntsman's Warmask that never fires** (#47): a wearer of the mythic whose Mark of Hircine never appeared in any fight of a minute or more this session gets the `ⓘ`, the way Roar of Alkosh and Roaring Opportunist wearers do; the mark is placed by a bash or a fully charged heavy attack, and one placed anywhere in the session clears it. The issue asked for the opposite, a flag on a wearer who bashes, since a bash can move the mark from the boss to an add; the survey over 91 split logs of September and October 2026 found 29 of 30 wearers bashing in 96% of their fights of a minute or more, and the mark on a unit other than a boss in a third of boss fights, half of those units being adds a group kills on purpose (Sunspire's Eternal Servants, Kyne's Aegis's Lieutenant Njordal), so such a flag would have sat on every wearer and been wrong a third of the time. No wearer in those logs went a session without a mark; the rule is for the one who does. No row highlight
- **Build issues: no food or drink** (#54): a player with no food or drink buff as the fight began gets the `ⓘ`, with the rule stated: the long-term effects the log lists for them are matched against the app's table of the game's 92 food and drink effects, the one the build window's Food line uses, so a consumable newer than the table reads the same way (the finding says so). A meal eaten during the fight is noted with its time, and a food that was up at the pull and faded before the end, with nothing eaten after it, gets its own finding naming it and the time; a drink the game logs as several effects is out only when all of them have faded. Over 91 split logs of September and October 2026 (1,681 fights, 14,895 player-fights) 535 player-fights (3.6%) pulled without, 39 named characters among them, and 13 saw their food run out mid-fight; no player without a match carried anything that looked like an unknown consumable, so the gap was a missing meal every time
- **Home page** (#58): a one-page site at https://xop.co/eso-live-encounterlog-sets-abilities/, published by GitHub Pages from `site/`: the icon and the tagline, download buttons for the current release (installer, portable zip, Linux tarball), the user guide link, the main-window screenshot, nine feature cards with their screenshots, the three get-started steps, the credits, and a "Fork me on GitHub" ribbon. The page has no JavaScript and loads nothing from outside the site. Its Open Graph and Twitter card tags name a 1280×640 social card (`site/social-card.png`, drawn by `scripts/build_social_card.py` from the icon and the main-window screenshot) so a pasted link unfurls with a picture; the same file is the repository's social preview. `scripts/build_site.py` fills the version and the three asset links from the latest release and copies the screenshots the page uses, and `.github/workflows/pages.yml` publishes the result after every change to the page and after every release

### Changed
- **Dependency floors**: `PySide6-Essentials` 6.12.0 or newer, the first release past Qt's October 2026 security advisories, which affect every release from 6.9.0 to 6.11.2; and `Pillow` 13.0.0 or newer, since 12.3.0, the old floor, is among the 41 advisories that 13.0.0 closed, one of them critical. Neither changes what a build installs: the 0.12.0 builds already resolved to both

## [0.13.3] - 2026-10-25

### Added
- **Elemental Catalyst tracked** (#53): a default rule `Elemental Catalyst = 142610 142652 142653 on boss`, the share of the fight any of the set's three weaknesses (Flame, Frost, Shock: critical damage taken up 5% each) was on the boss, shown when someone applied it like the other boss debuffs, and in the Examples list. The set is an alternative to Lucent Echoes for a group's critical damage. In all 891 split logs of 2026 it appears in two Kyne's Aegis sessions, both also running Lucent Echoes, with a DPS wearer in one (22 of 24 fights, median uptime 53%) and a tank in the other (one fight, 78%); all three weaknesses were up together for 7% and 51% of those fights, so the row usually shows one weakness, not the full 15%. A saved rules text is not given the line; tick it in Examples

### Changed
- **Tracked effects** (#48): Powerful Assault is no longer expected in a large group. The set's buff is usual in a trial, but nobody has to bring it, so a fight without it is not a mistake worth a red `0%` row; its row now appears only when someone had it, like the boss debuffs. The other five group buffs and the taunt are expected as before. A saved rules text has the `expected large` that 0.12.0 put on its Powerful Assault line taken off again when the app starts; a line you gave other sizes (`expected all`, say) or renamed is left as written. The Examples list offers the line without the words
### Fixed
- **Werewolf bar** (#49): the game sometimes writes a werewolf bar in place of a player's human bars, and the Rockgrove log of 2026-10-24 showed that bar can be stale: one bar written as both human bars, three werewolf skills beside Razor Caltrops and Inner Fire, for a player in form the whole log who cast Hircine's Rage and Ferocious Roar in every fight and never those two. The app took the logged bar for the werewolf bar, drew it as both human bars and left the Werewolf line empty. A logged bar holding three or more werewolf skills is now dropped before anything reads it, the build-issue rules included, and the Werewolf line is rebuilt from the player's casts for every werewolf alike. Over the September and October split logs this changes three players: that one, and two anonymous players on client 12.0 whose werewolf bar was logged as the front bar and no longer shows twice.

## [0.13.2] - 2026-10-24

### Changed
- **Buff timeline** (#45): a group buff that reached only one or two people is drawn as an unbroken, cross-hatched span rather than a dotted line. The dots read like a buff flickering at half uptime, which is a different problem (how long it lasted) from the one the row flags (whom it reached). The hatch is the effect's colour over the row's full height, so the span still reads as up, and spans that overlap or meet are drawn as one. The row's click summary says `Hatched` where it said `Dotted`

## [0.13.1] - 2026-10-24

### Changed
- **Buff timeline**: a tracked rule that is expected in a group of this size but never came reads `0%` with its label in dark red and bold, so a missing buff or debuff is seen at a glance; the dark theme uses a lighter red. The hover text still says why the row is there.

## [0.13.0] - 2026-10-24

### Added
- **Effective penetration and crit damage on every player's row** (#37): after the damage shares, `p:18199 cd:121%` gives the player's effective penetration and critical damage over the fight, computed as the build window's sections compute them (each second capped, the Settings' assumed Champion Point rows included), in both views and in the copied text. Hovering it gives the caps, the shares of them and the share of damage dealt over each; clicking it opens the build window at the two sections. A player who dealt no damage has no token
- **The Trial dummy's own debuffs are credited** (#37): the "Target Iron Atronach, Trial" puts Major and Minor Breach, Crusher, Roar of Alkosh, Minor Brittle and Elemental Catalyst on itself when it spawns and keeps them, so a log session that starts after the spawn has no line for them. The penetration and crit figures now credit them by the dummy's name for the whole fight, as Combat Metrics reads them from the game at the pull, and a fight against it counts as instanced (18,200). Checked against a Combat Metrics report of a 25 s parse: own penetration 3,126 and the dummy's 17,030 give its maximum of 20,156 exactly, and the effective figures agree (18,200 and 124.9% against its 18,200 and 124.4%). The same check showed the summoned bear's ultimate reads `Guardian's Savagery` (or `Guardian's Wrath`) on a bar, which the skill-line table did not know, so Advanced Species counted one Animal Companions ability too few; both names are now in the table
- **Penetration and critical damage in the build window** (#37): two sections under the gear grid list where a player's Offensive Penetration and Critical Damage come from and how they stand against the caps (18,200 in dungeons, trials and arenas, 9,100 overland; 125%, 155% with Above and Beyond), the way LunaCairu's PenCrit Calc sheet and the Hyperioxes calculators do with checkboxes. The player's own rows come from the log: the passives on their build (Concentration per light piece, Dexterity per medium piece, Hemorrhage, Piercing Spear, Fated Fortune, Advanced Species and Splintered Secrets per slotted ability, Dismember, Feline Ambush, Hunter's Eye, Twin Blade and Blunt and Heavy Weapons per axe or mace, Blessing at the Peak, Above and Beyond, valued by the game's own texts and by rank), the mundus stone with its Divines pieces, each set at its worn piece count from a new bundled table of UESP's set texts (`data/sets/offense.json`, `scripts/generate_set_offense.py`), and Sharpened weapons; a two-bar value reads `front / back`, a conditional bonus `up to`. The group's rows are the debuffs on the boss (Major and Minor Breach, Crusher valued from the caster's glyph, Roar of Alkosh, Crimson Oath's Rive, Runic Sunder, Crystal Weapon, Tremorscale; Minor and Major Brittle, Elemental Catalyst's weaknesses) with uptime and who applied them with what set or glyph, and the buffs on the player (Major and Minor Force, Lucent Echoes, Fated Fortune's proc), valued as Combat Metrics values them. The totals give the player's own figure, the sum with every debuff at full uptime, and the effective figure: each second's effects added to the player's own, capped, and weighed by the damage dealt that second, as Combat Metrics weighs each hit, with the share of damage dealt over the cap. Champion Point stars that only change a stat never appear in the log (four trial logs, 2,292 builds), so Settings chooses which to assume: Piercing, and Fighting Finesse in solo and small-group fights (never in a group of five or more), on by default, Backstabber and Force of Nature (valued from the status effects measured on the boss) off; they show as assumed rows and apply without a restart. The target counts as a trial boss when the zone is normal or veteran or a trial dummy's own debuffs are seen
- **The dps figures look like links** (#34): the header's group DPS, which opens the dps over time graph, and each player's DPS, which opens their damage window, looked like plain text until hovered, and the damage window had no other way in. The group figure now ends in a small line of the graph's own kind in the link colour, and each player's figure in three small bars in the muted colour, inside the link, so hovering or clicking the mark works as on the figure. Names are unchanged. The marks are drawn by the app, follow the pane's font size and stay crisp on a scaled display; copied text is unchanged
- **Possible build issues** (#16): a `ⓘ` after a player's class on the fight pane, only when the app found something in the build they pulled with; hover it for the list, click it for each finding with the rule behind it, set and skill names linking to ESO-Hub, and the build window repeats the list under its header. Eight rules, decided on 2026-10-24 and checked against 83 split logs of September and October 2026 (1,615 fights, 13,998 player-fights, 393 characters), which 17% of the characters seen would get a note from: Nirnhoned on an off-hand weapon (Dual Wield Expert counts 6% of an off-hand weapon's damage; 17 characters); the same glyph on both weapons of a bar, whatever the glyph (measured on those logs, identical glyphs share one cooldown: the same glyph from one player never fired twice within 4 seconds whether a bar carried it once or twice; 22 characters); two or more heavy armor pieces on a damage dealer who has not taunted this session (one piece is the Undaunted Mettle norm; 9 characters); a weapon skill on a bar holding another weapon, the back bar under Oakensoul Ring excepted (14 characters, Stampede on a staff back bar the commonest); Elemental Drain slotted, the finding stating both morphs (5 characters); Roar of Alkosh or Roaring Opportunist worn at five pieces and never firing, judged per logging session over fights of a minute or more and cleared by one fire (3 and 8 characters); Pearlescent Ward, Xoryn's Masterpiece or Lucent Echoes complete on one bar only (3 characters, two of them tanks at four of five on the front bar); and a tank with no taunt or pull on either bar and no taunt logged this session, a tank being a player whose largest pool is health, who holds a shield, an ice staff or five heavy pieces, who dealt under half an equal share of the group's damage and who is not a healer by staff or healing (real tanks in those logs dealt a median tenth of an equal share; 3 characters). The weapon skill lines come from a new bundled table of UESP's player skills (`data/skills/weapon_skill_lines.json`, 605 ids). Replaying 9 split logs (181 fights, 1,594 player-fights) through the old and the new engine changed nothing but the new key.

### Changed
- **The fight list's marks**: a fight in which a player died is marked `☠` in place of `(d)`, and a fight with a player whose build has a possible issue is marked `ⓘ` after it; the copied text carries neither, as before.

## [0.12.0] - 2026-10-24

### Added
- **Expected effects** (#13): a tracked-effect rule shows when its effect was up, or, with `expected solo | small | large | all`, at `0%` in those group sizes when it was not (one player, two to four, five or more; `expected` alone is all). A rule neither seen nor expected has no row on the strip and no item in the copied text. The defaults expect the six group buffs in a large group and the taunt in small and large groups; the boss debuffs and Crux show when they happened. Replaying 16 split logs (241 fights, every tenth log by name) through the old and new engine: a fight now shows 1.0 item solo, 4.0 in a small group and 9.7 in a trial, of which 1.5 are expected buffs reading 0%; every item left off had read 0, was not seen and was not expected, and nothing else on the line changed. A strip row that is expected but empty says so when clicked
- **Touch of Z'en stacks** (#27): the game logs 126597 with a stack count of 1 every time (3,577 lines in four trial logs), so the default rule read `1.0/1`. A new measure, `dots`, counts the wearer's damage-over-time effects on the boss while their Z'en is on it, at most five, the way Combat Metrics does (LibCombat's UpdateZenData); an effect counts when the log shows it ticking as damage over time. The default rule uses it: the 8 fights of that sample with Z'en now read from 0.9/3 to 4.9/5, mostly over 4, with the same uptime as before. Each wearer's Z'en is measured on its own
- **A saved rules text is upgraded once** (tracking version 3): the seven default group-buff and taunt lines get their `expected` words, by name, and a `Touch of Z'en = 126597 … stacks` line becomes `dots`. A line renamed or already flagged, and every other line, stays as written
- **Who applied a buff and who had it** (#19): a click on any row of the buff timeline strip, label or bar, opens a summary of the whole fight: each caster's uptime, how much of it no other caster covered, and their spans; each receiver's uptime, and for a stacking rule its peak and the time at the peak; and a grid of caster against receiver when there are only a few of each. It closes on a click elsewhere or Esc. Tracked-effect rules now record who applied each span; replaying 110 fights from 6 split logs gives the same uptimes as before
- **The werewolf bar** (#17): since Update 50 a werewolf fights with a bar of its own, which the game never writes into the log, so the fight view, build window and plain copy showed only human bars the player did not use. A player who spent part of a fight in werewolf form now gets a third line, `Werewolf`, with the bar rebuilt from the werewolf skills they cast this session, in the skill line's order and with their morph as the ultimate, and the share of the fight spent in form, `in form 100%`. Feral Carnage and the other Carnage casts count as their Pounce's slot; Feeding Frenzy, the Roar synergy, does not count. Measured on 55 split logs of July to October 2026: of 58 player sessions with werewolf casts, 55 cast exactly five bar skills and none ever cast a sixth, and the session's casts up to a fight's end give the whole bar in 94% of fights. Werewolf players spent 1,234 of their 1,524 fights wholly in form
- **Damage window** (#21): click a player's DPS figure for their damage in that fight, broken down the way Combat Metrics breaks it down: one row per ability (a pet's marked `(pet)`), largest first, with damage, share, hits, crit %, largest and average hit and DPS; a table of the targets hit with the damage and span on each; and a *Boss targets only* switch in a fight with a boss. Hovering the figure shows the dps time it divides by and what the figures would read over the whole fight
- **Shares beside both figures** (#21): the % column reads `boss % / total %` like the DPS column reads `boss / total`: the player's share of the group's damage to the bosses, then of all its damage. In the copied text too
- **DPS over time graph** (#21): click the group DPS in the fight header, or **DPS graph** on the toolbar, for the group's and each player's dps across the fight, drawn as Combat Metrics' graph tab draws them: the average over a window of 1, 5 (the default), 10 or 30 seconds, or the running figure (the live dps as it stood at each second). The group has the upper panel and the players the lower, each on its own scale, sharing the time axis. A legend of checkboxes picks the lines, the first eight players on to begin with and a player past the eighth dashed in a reused colour; hovering gives every line's value at that second; a *Boss targets only* switch narrows the lines to the bosses
- **Combat Metrics credited**: About and the README's Credits name Combat Metrics by Solinur and its LibCombat library as the reference the dps figures follow, with links to the addon and its source

### Changed
- **The buff timeline strip is always on** (#25): it is now the only view of the tracked effects in the fight pane, and its Settings checkbox is gone. The text uptime line under the fight header is dropped, since each row's label already carries the rule's text, mob counts and stack figures included; **Copy fight** keeps the line, as text is all a paste can carry. A fight in which none of the strip's built-in buffs was up (a solo fight, say) still draws its tracked rows. An old config's `experimental.buff_timeline` key, on or off, is ignored and left out on the next Save
- **Buffs above, debuffs below** (#26): the strip's rows on your side (`group`, `self`, `pets`) come first and the rows on the enemy (`boss`, `enemies`, `mobs`) after, with a thin line between; each side keeps its order, built-in rows first, then the rules as written in Settings
- **Documentation by reader** (#22): the README covers installing and turning on logging; the user guide holds every screen and setting, the tracked-effect rules, what the numbers are based on and troubleshooting; the development guide holds building, refreshing game data and the esobuild.com export. Corrected along the way: DoT ticks have counted in DPS since 0.10.0, a fresh install tracks six boss debuffs and Crux (not seven boss debuffs), the full default Off-Balance line, and the timeline's hover text does not show ability ids
- **DPS divides by dps time, as in Combat Metrics** (#21): every DPS figure divides by the span of the hits it sums, first hit to last and a second at least, not by the fight time: a player's by the span of their own hits, their boss DPS by the span of their hits on the bosses, the group's by the span of the group's. The fight time stays on the history line and in the header, which adds the group's dps time when the two read differently: `1:40 (dps time 1:32)`. Measured on 113 of the maintainer's split logs (1,941 fights with damage, 564 with a boss), the group's figure rises by a median 1.0% in boss fights of a minute or more (p90 5.9%), a player's own by a median 5.8% (p90 41%) and their boss DPS by a median 9.7% (p90 75%); a lone hit now reads as its own value per second. Combat Metrics' own group DPS divides by the logging player's dps time, which differs from the group's by a median 8.5%; the group's own span is used here. What the engine never counted stays uncounted, all of it negligible: hits on units the log never added (0.07% of damage), on non-hostile units (0.00%), in the two seconds before BEGIN_COMBAT (0.04%) and in the 1.3 s after END_COMBAT (0.02%)

### Fixed
- **Rampage in place of the werewolf ultimate** (#17): at full Fury the game lists Rampage (Enduring Rampage for Pack Leader) in the logging player's ultimate slot, so that slot changed from fight to fight and showed as text. It now shows the morph, Werewolf Berserker or Pack Leader, and its hover says it was listed as Rampage. Group members' slots never read Rampage, so every player now looks alike
- **Werewolf icons**: Update 50 gave Pounce, Brutal Pounce, Feral Pounce, Rending Claws and Claw Fury icons named `u50_ability_*`, and Rampage uses an achievement icon; none was bundled, so those skills showed as text. The icon extractor now also takes every update-named skill icon (`u<NN>_ability_*`, 66 icons including Crypt Transfer's) and Rampage's, 67 icons in all
- **The engine worker is freed when the window closes** (#18): the window asked the UI thread to take over the worker after the engine thread had ended, which Qt refuses ("Cannot move to target thread", printed at every close), so the worker was never deleted and was left to Python's garbage collector, on whichever thread happened to be allocating. The worker now moves itself to the UI thread as its thread finishes, takes no more requests, and is deleted there. The test suite also frees each test's windows on the UI thread before the next test (about 40 main windows used to stay alive to the end), and runs as one process again on CI

## [0.11.0] - 2026-10-15

### Added
- **Class Mastery passives beside the class** (#15): a pure-class build's masteries follow its class in the player row, `NB: An Eye for Exploitation, Above and Beyond`, on the build window's mundus and food line, and in the plain copy. A mastery is known from the player's passive list when its effect is always on, and otherwise from the effect it fires with the player as its source (kept for the rest of the session once seen), including the five that fire under their buff's name: a Dragonknight's Lead from the Front gives the group Major Berserk, a Warden's Tundra's Maw puts Major Brittle on enemies and Bountiful Harvest gives Major Heroism, a Nightblade's Cutthroat's Focus marks its attacker. Across 73 split logs of September and October 2026 that names a mastery for 90% of pure-class player rows; a twelve-player Sunspire run shows all twelve by its last fight. Five masteries fire nothing the log names (Share the Spoils, Nocturnal Inspiration, Conservation of Energy, Bastion of Light, Devout Guardian) and are not shown

### Changed
- **Players ranked by boss damage first**: the rows of a fight with a boss are ordered by damage dealt to the bosses, then by all damage; a fight without a boss keeps the order by all damage
- **Skill lines come from the passives, and only the borrowed ones show** (#14): the class skill lines are read off the class passives in each player's PLAYER_INFO list (a bundled table of 203 passive ids from UESP's player skill table, `scripts/generate_class_passives.py`) instead of being guessed from the slotted abilities, which fill in only for a line whose passives a character has not learned. The fight view and build window show just the lines a build borrows from another class, each after a plus sign, `NB +Herald`, `Arcanist +Assassination +Dawn`, so a stock build shows only its class. Measured on 7,019 distinct builds in those logs: the passives name all three lines for 98.5% and never contradict the old guess, which had missed a line in 56%; of the 489 subclassed builds, 133 show differently, 18 of them a line borrowed purely for its passives that the old guess could not see

## [0.10.0] - 2026-10-12

### Added
- **Boss DPS beside total DPS**: in a fight with a boss, each player's row and the fight header read `boss / total`, for example `34.3k / 39.5k`: the damage dealt to the units the game flags as bosses, then all damage dealt. A fight without a boss keeps the single total. The game's flag is reliable in dungeons and trials (both Z'Maja and her Shade, both Lucent Citadel twins); the Infinite Archive's arc bosses carry no flag, so those fights show the total alone

### Fixed
- **DPS counted only direct hits**: damage-over-time ticks, what got through a block and what an enemy's damage shield absorbed were never summed, so every DPS figure the app showed was low. Measured on 29 of the maintainer's split logs (990 dungeon and arena fights, 34 trial fights), the ticks were 26% of all damage dealt, and the top player's DPS in a boss fight of a minute or more was understated by a median 35% in dungeons and 52% in trials, up to 79%. The six results Combat Metrics sums now count; hits the target was immune to, reflects and overkill still do not. The figures now agree with Combat Metrics and ESO Logs in what they count

## [0.9.2] - 2026-10-12

### Added
- **The window remembers where it was**: its position, size, maximized state and the split between the fight list and the detail pane are saved when the app closes and restored on the next start. A window last seen on a monitor that is no longer attached is brought back onto a visible screen. Stored under `window` in the config file

## [0.9.1] - 2026-10-10

### Changed
- **The timeline strip no longer says "experimental"**: the word painted in the strip's top-right corner is gone. The strip and its setting are otherwise unchanged

## [0.9.0] - 2026-10-09

### Added
- **Boss debuffs in trash packs**: a rule `on boss` has nothing to measure in a fight without a boss, so it measures every hostile the group fought instead, and both it and a rule `on enemies` then say how many of the pack's mobs the effect reached: `Alkosh:45% on 7 of 12 mobs`, `Touch of Z'en:2.1/5 on 6 of 12 mobs`. The pack is the mobs the group hit plus any a tracked effect landed on, and the timeline row says `mobs` beside such a rule. In a boss fight nothing changes. Fights without a boss are most fights: 281 of 376 in twelve trial and dungeon logs of 2026, with up to 71 mobs hit, where Off-Balance reached up to 27 of 32 mobs with 7 at once, Major Vulnerability 7 of 18, Minor Brittle 18 of 32 and the taunt 20 of 32
- **`each`**, a third measurement beside `uptime` and `stacks`: the effect on every unit of the scope separately, over the time that unit was alive in the fight, averaged. `Taunt = 38254 on boss each` is the taunt's measure (#9), each boss to its death and the mean over the bosses; `Courage each = 109966 on group each` is the mean of the players' own Major Courage uptimes, an example in the picker

### Changed
- **The whole uptime line is rules**, so every item can be removed: the six group buffs and the taunt, tracked in code until now, are the first seven lines of the default rules, named in full (`Major Courage:87%` where the line read `MCourage:87%`), and **Examples…** offers them again to anyone who deleted one. A rules text saved by 0.8.0 is given the seven lines in front of it once, so nothing disappears on upgrade, and a rule already written under one of those names stays as it was. Two things follow from the buffs being rules: they are measured whatever the group size (the line needed three players before, so duo and solo fights now see them), and a buff that never appeared reads `0%` rather than being left off the line. The numbers agree: replaying twelve logs of 2026 through both, the six buffs read the same in 690 of 745 readings, and in the other 55 (46 of them Major Courage, the buff refreshed most) the rule reads higher, never lower, because the old code ignored an UPDATED refresh when it had missed the GAINED before it, though the buff was up (a 12 s fight that read 7% reads 100%). The taunt reads the same in 52 of 79 boss fights and higher in 27 of them (lower in one, by 5 points), for two reasons the rule gets right: a taunt already on the boss at the pull, which the old code dropped at BEGIN_COMBAT until the tank's next refresh (twelve fights, one 7.7 s fight read 0% and reads 100%), and a boss or add that arrived after the pull or was gone before the end, now measured over the time it was there rather than the whole fight

- **Settings no longer calls the buff timeline experimental**: its checkbox sits under the tracked-effect rules it draws, in the one Tracked effects group, and says what the strip does. The setting itself is unchanged
- **Timeline labels that do not fit**: a row label wider than its column (`Off-Balance:11% on 2 of 11 mobs`) is cut with an ellipsis instead of losing its start, and hovering any row's label shows it whole with whose effect it is; a built-in row's hover gives the effect's full name

### Fixed
- **An effect left on a corpse ran into every later fight of the zone**: the game does not always write FADED for an effect on a unit that dies or is removed, and a tracked rule kept such a span open, so Hemorrhaging or Off-Balance left on a mob that died counted as up for the rest of the zone (in 124 of the 376 fights a span was still open on a dead or removed unit when the fight ended). A unit's death or removal now ends its spans, and a zone change ends the spans on hostiles and pets

## [0.8.0] - 2026-10-09

### Changed
- **Death recap button is just the skull**: the red chip on a dead player's row reads `☠`, or `☠ ×3` for three deaths, instead of `☠ Death recap ×3`, which wrapped onto a second line next to a long class line. Hover and click are as before

### Added
- **Tracked effects** (#10): Settings → Tracked effects takes rules of your own, one per line, `Name = ability ids on self | group | pets | boss | enemies`, with `stacks` for an effect that stacks, and each rule adds an item to the uptime line of every fight, in the fight pane and in copied text, whatever the group size: `Off-Balance:17%` for the share of the fight the boss was off balance under any of the rule's ids, `Crux:2.1/3` for the mean and peak count held. The rules are plain text to share by copy and paste, and a tracker exported from the HyperTools addon can be pasted as a line as it is. A fresh install starts with seven rules (Off-Balance, The Morag Tong, Minor and Major Brittle and Roar of Alkosh on the boss, Touch of Z'en stacks on the boss, Crux stacks on yourself), the box says how many rules it holds and which lines it skips, and **Examples…** opens a list of sixteen example rules with what each tells you, to tick and add under your own or to copy for sharing. When the experimental timeline strip is on, each rule is a row of it, a stacking effect's bar rising with the count, and every row of the strip now says whose effect it is beside its label: `group` for the group buffs, `boss` for Major Vulnerability and the taunt, and a rule's own scope. Checked on nine trial and dungeon logs of 2026: Off-Balance on a trial boss reads 4 to 28% per fight, Crux 1 to 3 on the Arcanist

## [0.7.1] - 2026-10-09

### Changed
- **Taunt marks stand out** (#12): the ring on an ability a player taunted with is wider (an eighth of the icon), has a dark hairline outside it so it shows on any icon art and a light one inside, and pulses: it brightens and fades about once a second, in the fight pane and the build window. The name of a taunting ability that has no icon is bold as well as purple. The pulse redraws only the ringed icons, so the page does not move or reflow

### Added
- **User guide**: `docs/user-guide.md` walks through every screen with pictures the app draws itself: `scripts/capture_screenshots.py` renders the app offscreen over a log file, under a scratch config, and writes the pictures the guide and the README show, so they stay in step with the app. Linked from the README

### Technical
- **Design notes kept in the code**: the explanation of each hard problem (the encounter log's unit states and effect lines, fights the game cuts in two, roles, class skill lines and subclassing, ability icons and ESO-Hub links, scribed skills, builds and weapon types, set names, group buff uptimes, taunts, pets, death recaps, the timeline, the GUI and the engine thread) now lives in the docstring or a `# Design:` comment of the code that solves it, and `scripts/build_design_doc.py` collects them into `docs/design.md`, linked from the README and the development guide. Docstrings that only named their function were written out for the effect handler, group buff tracking, pets, taunts, skill line inference and the gear data generator
- **Repository tidy**: the five merged worktrees and their branches are removed

## [0.7.0] - 2026-10-09

### Added
- **Weapon types in the build window** (#8): the gear grid's Weight column is now Type, and a weapon row says what the weapon is, as the game names it: Inferno Staff, Ice Staff, Lightning Staff, Restoration Staff, Greatsword, Battle Axe, Maul, Axe, Mace, Sword, Dagger, Bow or Shield. Armor rows show their weight there as before. The log never names a weapon's type, so the item id is looked up in a bundled table of every weapon and shield in UESP's item database (`data/items/weapon_types.json`, 62,896 items, built by `scripts/generate_weapon_types.py`, which can also read a reply from UESP already saved to disk). All 174 weapon ids in 20 recent logs were in it; a weapon from a set newer than the table shows a dash. The table replaces the list of restoration staves the healer role relied on, which it answers as well

- **Taunts** (#9): for a group of three or more fighting a boss, and for anyone who taunted, the uptime line gains `Taunt:NN%`, how long the boss had a taunt on it: averaged over the bosses when a fight has several, and a boss killed before the end is measured to its death. On each player's bars, an ability they taunted with in that fight is ringed in purple (its name in purple where it has no icon), in the fight pane and the build window, and copied text lists them (`taunted with Inner Rage ×262`). The experimental timeline strip gets a Taunt row. No list of taunt skills is involved: the log records every taunt, as a TAUNTED event that shares its cast tracking id with the taunting skill's own cast, and as the Taunt debuff on the enemy, whose spans give the uptime. Destructive Clench with an ice staff is logged as Frost Clench under another id and is recognised by the icon the two share. Checked on 1,361 taunts in twelve logs of October 2026

### Fixed
- **Group buff uptimes counted a buff only on the player who cast it** (#11): the uptime line's MCourage, MForce, Mslayer, PA, LE and PW percentages are the share of the fight the buff was on any group member, but the engine never saw a buff one player put on another. An EFFECT_CHANGED line carries a ten-field unit state for the source and another for the target, and the target id was read from the source's shield value, almost always `0`, in place of the target's own id, so only a buff a player gave themself counted. Buffs that come from someone else were undercounted or missing: Lucent Echoes was absent from most uptime lines, Major Slayer and Major Force often read 0% when they were up all fight, and Major Courage read tens of points low. Replaying nine trial and dungeon logs of this year (170 fights of three or more players) through the old and the new engine, the uptime line changes in 143 of them, and each buff is now seen on all twelve players of a trial group rather than on one. The experimental timeline and the taunt tracking read the target correctly already and are unchanged. A side effect: the same wrong id had been filling the engine's table of supposed pets with shield values, and a unit whose id happened to match one had its damage or healing credited to a group member at random. That table is no longer filled, and in five of the 170 fights a player's DPS moves by up to 1%

- **Pet damage and healing count as the owner's**: the damage a player's pets deal (Blighted Blastbones, Skeletal Archer, a Warden's Wild Guardian, a Sorcerer's atronachs and Clannfear, a Nightblade's Gloom Wraith, a companion) is now in that player's DPS and in the group DPS, and the healing a pet does (an Arcanist's Glyphic of the Tides) in their healing. The log names the owner of every summoned unit (ownerUnitId, in UNIT_ADDED and UNIT_CHANGED) and the engine had ignored it, so pet damage was credited to nobody. A boss's summons have an owner too and stay nobody's; a pet that expires loses its owner a moment before the game removes it, and deals nothing after that; a unit id the game hands out again is only a pet if its new owner is a player. Across nine trial and dungeon logs of this year, pets dealt between nothing and 8% of a group's damage (Sunspire, with two Necromancers) and one Necromancer gained 17 million damage over a Maw of Lorkhaj run; the engine now credits every pet hit the logs carry, 64 million damage in all, matching an independent count of the log lines exactly, and no player's own DPS changed. The uptime line is unaffected

- **Saving settings could crash the app**: pressing Save in the Settings window restarts monitoring, which replays the current log session on the engine thread. The closed Settings window was left for Python's garbage collector to free, and its path rows pointed back at the window, a cycle only that collector could free, on whichever thread happened to be allocating at the time: the engine thread, mid-replay. Freeing the window's Qt objects there aborted the app, with nothing in the crash log but the engine's position in the log. The window now deletes the closed dialog itself, on the UI thread, and nothing in the dialog points back at it. Reproduced and confirmed on a Sunspire log: the real Save flow aborted every time; with the collector off, or with the dialog deleted on the UI thread, it never did

- **Fights listed twice after saving settings**: Save restarts monitoring, but the engine only reaches the restart once the replay it is in the middle of has finished (the session loaded at startup, or by an earlier Save), and that replay keeps sending fights meanwhile. The window cleared its history the moment Save was pressed, so the rest of the old replay refilled it and the new replay's fights were listed under them, the first copy without the timeline the new setting had just turned on. The history is now cleared when the engine reports that the restart has begun, and fights sent before that are dropped. A review opened from a file keeps its list across the restart

## [0.6.6] - 2026-10-06

### Fixed
- **Three Cyrodiil sets under each other's names**: Colovian Highlands General, Jerall Mountains Warchief and Nibenay Bay Battlereeve each showed under another of the three names, wherever a set is named: the fight view, the build window and copied text. Their ESO-Hub links opened that other set's page as well. The LibSets workbook the set names come from has the three names one set out of place; the gear data generator now gives those set ids the names the game uses

- **Three newer sets shown as numbers**: Prowler's Talisman, Tarcyr and Mylenne Moon-Caller showed as `Set#854`, `Set#876` and `Set#877` with no ESO-Hub link, and the build window did not treat Prowler's Talisman as a mythic. The bundled LibSets workbook is now the one of April 2026, which knows them

- **Set names spelt as the game spells them**: 22 sets carried the LibSets workbook's spelling in place of the game's. The perfected Cloudrest and Blackrose Prison sets read "Perfect Arms of Relequen", "Perfect Mender's Ward" and so on, where the game says "Perfected"; Bloodspawn read "Blood Spawn"; and eleven had a letter or a word out of place (Icy Conjurer, Claw of Yolnahkriin and its perfected version, Encratis's Behemoth, Lady Malygda, Languor of Peryite, Bastion of the Draoife, Judgment of Akatosh, Black-Glove Grounding, Ayleid Refuge, Aetheric Lancer). Every set name the app holds now matches the Update 51 client's own table of set names. The ESO-Hub links of these sets are unchanged

### Technical
- **Game data export for esobuild.com**: a new script, `scripts/export_esobuild_assets.py`, builds a zip of game data for the esobuild.com site: every `ability_*` icon at 64 px under the game's file names, and tables keyed by the game's ids for abilities (name, icon, skill line, type), skill lines, mundus boons and sets, with a manifest naming the client version and each source. Icons come from the installed game, abilities and sets from UESP's ESO log export, page paths from ESO-Hub's sitemaps. The bundle is published as a release asset under its own tag and is not part of the app. The steps of `scripts/extract_ability_icons.py` are now functions the export calls; the icons that script writes are byte for byte the same. No change to what the app shows

## [0.6.5] - 2026-10-06

### Security
- **Current Python and OpenSSL in the Windows build**: the Windows app was built with Python 3.11.9 (April 2024), the last 3.11 release that has a Windows installer, so it carried none of the security fixes made to Python since, and its OpenSSL was 3.0.13 from January 2024. That is the code that checks for an update and downloads the installer. Both builds now use Python 3.14, and take its newest patch release at build time rather than the copy cached on the build machine; on Windows that is 3.14.8 with OpenSSL 3.5.9 at the time of the change

- **No stray copy of OpenSSL**: the app also shipped a second pair of OpenSSL libraries, whichever ones were on the build machine's path, packed in for a Qt network module the app never uses (the update check goes through Python). That module and those libraries are no longer in the build

### Changed
- **Smaller download**: the Windows installer is about 7 MB smaller (about 37 MB, was 43 MB) and the installed app about 26 MB smaller. The build installed all of Qt for Python, and Qt's PDF, QML, virtual keyboard and network libraries were packed into the app although nothing uses them. It now installs only the part of Qt the app uses

### Technical
- **Dependency and tool versions**: `requirements.txt` asks for `PySide6-Essentials` in place of `PySide6`; the gear data generator reads the LibSets workbook with `openpyxl` directly, so `pandas` and `numpy` are no longer build dependencies (the generated module is byte-for-byte the same); minimum versions are raised: `PySide6-Essentials` 6.10.1 and `pyinstaller` 6.15.0 (the first for Python 3.14), `Pillow` 12.3.0 (earlier releases have known vulnerabilities) and `platformdirs` 4.8.0 (the first with the `WIN_PD_OVERRIDE_LOCAL_APPDATA` variable the development guide relies on); the GitHub Actions used by the build move off the deprecated Node 20 runtime (`checkout` v7, `setup-python` v7, `upload-artifact` v7, `download-artifact` v8, `action-gh-release` v3.0.3, pinned to its commit); the workflow's token is read-only except in the release job; UPX is switched off in the PyInstaller spec, where it only took effect on a machine that had UPX installed. A `return` inside a `finally` block, which Python 3.14 warns about, is removed from the archive action

## [0.6.4] - 2026-10-06

### Fixed
- **Stray backslash in four set names**: Mara's Balm, Runecarver's Blaze, Spriggan's Vigor and Siegemaster's Focus showed as `Mara\’s Balm`, `Siegemaster'\s Focus` and so on, wherever a set is named: the fight view, the build window and copied text. The LibSets workbook writes those four names with an escape character, which the gear data generator now removes. Their ESO-Hub links are unchanged.

### Technical
- **Repository tidy**: the installer zips and folders of the 0.2.3 terminal version are removed from the repository (about 90 MB); documentation moves under `docs/` (`reference/`, `research/`, and `archive/` for the terminal version's documents), with a new `docs/development.md`; completed OpenSpec changes are archived; `pyproject.toml` configures pytest in place of the path setup at the top of each test file, and the outdated `setup.py` is gone; `gear_set_database_optimized` is renamed `gear_set_database`; and about 720 lines of terminal output code that no longer ran to any effect are removed from the engine. No change to what the app shows.

## [0.6.3] - 2026-10-05

### Fixed
- **One pull shown as two fights**: the game writes `END_COMBAT` and, a moment later, `BEGIN_COMBAT` in the middle of a fight, most often as the logging player is resurrected, and the app started a new fight there. A Tideborn Taleria kill of 129.5 s showed as fights of 66.8 s and 62.7 s. Combat that starts again within a second of ending, while an enemy the group hit in the fight's last ten seconds is still alive, now carries on the same fight: its damage, deaths, death recaps and buff uptimes cover the whole pull. The first part still appears as a fight when the game ends combat, and that same history line is brought up to date when the fight really ends. 48 logs of April to October 2026 held 53 such cuts, 0 to 484 ms apart, 45 of them straight after a resurrection was accepted; none of the 51 pairs between half a second and three seconds apart was the same pull. Replayed through the fixed engine, those logs' 854 stretches of combat make 795 fights: all 53 cuts are joined, and so are six trash pulls that ran into each other with a mob alive across the cut. A pack that dies as the next one is pulled still makes two fights

## [0.6.2] - 2026-10-05

### Added
- **Armor weight in the build window**: the gear grid has a Weight column that says whether each armor piece is light, medium or heavy, and the Armor heading counts the pieces of each (`5 medium, 1 light, 1 heavy`). The log gives a piece only as an item id, so the weight is looked up in a bundled table (`data/items/armor_weights.json`, 56,439 pieces from UESP's item database, built by `scripts/generate_armor_weights.py`). All 905 armor item ids in 48 logs of April to October 2026 were in it. A piece from a set newer than the table shows a dash until the table is refreshed

## [0.6.1] - 2026-10-05

### Changed
- **Healers are recognised by their restoration staff**: a player whose largest pool is magicka is now a healer when a restoration staff is equipped on either bar. Before, they had to out-heal their own damage in that fight, so a healer read as DPS on a short pull or one with little to heal. Out-healing your own damage still marks a magicka player a healer without the staff. In six recent logs every fight with ten or more players now shows one or two healers, where 23 of 34 showed none. The log does not name weapon types, so the staff is recognised by item id against a bundled list (`data/items/restoration_staves.json`, 4,776 staves from UESP's item database, built by `scripts/generate_restoration_staves.py`)

### Fixed
- **Plain heals were left out of the healing total**: the role heuristic counted critical heals and heal-over-time ticks but not plain heals, which the log writes as `HEAL` (the code looked for `HEALED`). The total is only used to tell healers from damage dealers

## [0.6.0] - 2026-10-05

### Added
- **Scribed skills show their scripts**: a grimoire's icon and name do not say which signature and affix scripts were scribed into it. The build card now lists each scribed skill under the bars as `Shocking Banner (Class Flourish / Heroism)`, hovering its icon names the grimoire and all three scripts, and "Copy fight" and the text reports use the same label. The skill links to its ESO-Hub scribing page and each script to its script page (new map `data/esohub/scribing_en.json`; `scripts/generate_esohub_links.py` now takes the maps to regenerate as arguments). The scripts come from the three extra fields on a scribed skill's `ABILITY_INFO` line, which the game writes once per session directly before the `PLAYER_INFO` of the first player seen with that combination. A skill shows `(scripts not in log)` when the game wrote it without scripts for that player (they usually follow by a later fight), or when the player's combination was already written for someone else and it could be more than one; the hover says which, and lists the candidates. The approach follows sheumais's ESO Log Tool
- **Player build window**: click a player's name in the fight view, in the detail or the compact view, to open that player's build for that fight in a window that stays open beside the main one. It shows the account and character name, race, class, champion points and role; the mundus stone and the food or drink they pulled with; both ability bars, front above back, with the fight view's hover text, ESO-Hub links and scribed-skill line; and a gear grid with one row per slot: set (linked to ESO-Hub), pieces of that set active, quality, trait, enchant and enchant quality, plus a poison row under a bar that has one slotted. A name is underlined in the link color while the pointer is over it, and a tooltip says what a click does. Everything comes from the `PLAYER_INFO` line the game writes as combat starts, so the window shows the build the player pulled with; item names, weapon types and armor weights are not in the log and are not shown. Mythic pieces are marked as such (the log calls them legendary)
- **Set pieces counted per weapon bar** (build window): a set's armor and jewelry count on both bars, and each bar adds its own weapons, a two-handed one as two. `3/5` means three pieces active on the front bar and five on the back, which the fight view's summed `5x` cannot show
- **Bundled data for the build window**: poison names (`data/items/poisons_en.json`, 50 poisons from UESP's item database, built by `scripts/generate_poison_names.py`; the log gives a poison only as an item id, and a crafted poison is named by its primary effect) and the ids of food and drink buffs (`data/buffs/food_drink.json`, 92 buffs from the LibFoodDrinkBuff addon, built by `scripts/generate_food_buffs.py`, whose `--check-log` lists food-style effects in a log that the table does not know yet)

### Fixed
- **Gear slot documentation**: `ESO_GEAR_SLOTS.md` and the README said the log carries 13 gear slots and never the back-bar off hand. It carries 17 slot names (back-bar off hand, both poison slots and costume among them) and leaves out empty slots; both documents now say so
- **`PLAYER_INFO` with no long-term effects**: a line whose effect list is empty was not parsed, which would have dropped that player's build. No such line has been seen in a real log
- **Wrong name on another player's scribed skill**: one ability id covers several focus scripts of a grimoire (Fiery, Fortifying, Magical, Restorative, Shocking and Sundering Banner share an id), and the id was named after whichever player's line came last, so a Fortifying Banner could be listed as a Shocking Banner. Scribed skill names are now tracked per player

## [0.5.1] - 2026-10-04

### Added
- **Linux build (experimental)**: releases now carry `esolog-tail-linux-x86_64-<version>.tar.gz`, a self-contained folder to extract and run (`./esolog-gui`), for 64-bit desktops with glibc 2.35 or newer (Ubuntu 22.04, Debian 12, Fedora 36 and later), X11 or Wayland. The release workflow runs the test suite on Linux and starts the built bundle on an X server before publishing it; it has not been run against a live game yet. On Linux the app finds the log in ESO's Steam (Proton) prefix (native and Flatpak Steam) and the default Wine prefix, the update prompt opens the release page instead of running an installer, and the Windows-only *Start at login* setting is hidden

### Fixed
- **Split files on Linux**: split logs keep the game's CRLF line endings on every platform. On Linux they were written with LF, so they were not byte-for-byte copies of the game's log
- **Archiving on Linux**: the guard that skips an archive while ESO has the log open relied on Windows file locking and did nothing elsewhere, so *Delete Encounter.log after a verified archive* could remove a log the game was still writing. On Linux the archive is now skipped when another process has the log open

## [0.5.0] - 2026-10-03

### Fixed
- **Deaths missing from the count**: a player killed by another player (a shared mechanic, PvP) is logged as `KILLING_BLOW` with no `DIED` event, and was never counted; and the death of the last player standing is written about 85 ms after `END_COMBAT`, so it was dropped from the fight it ended. Both are now counted, and the late one is added to the fight that just finished (the fight on screen redraws)

### Added
- **Death recap**: a player who died in a fight gets a **☠ Death recap** button on their row, in both the detail and compact views (`×2` for two deaths; hover for when and to what they died). It opens a window that lists, for each of that player's deaths, the last 5 seconds of damage and healing, oldest first: time before death, health after the event, the ability with its icon, its source, the amount, and how the hit was taken (hit, DoT, blocked, dodged, or absorbed by a named damage shield), with the overkill on the killing blow. Players the table does not list still get a button under it. The recap is read from the log's `COMBAT_EVENT` lines, including the killing blow, which the log writes just after the `DIED` line
- **Death cue in the fight history**: a fight in which a player died shows `(d)` after its boss or mob name in the history list, so the fights worth a recap stand out. The clipboard copy is unchanged
- **Death-recap icons**: the bundled icon set gains the game's 162 `death_recap_*` icons, which is what monster attacks use. `scripts/extract_ability_icons.py` now takes several `--prefix` families and extracts `ability_` and `death_recap_` by default

## [0.4.1] - 2026-10-03

### Added
- **About… (toolbar)**: version, project link, and credits: skill and gear set links and their hover text point to ESO-Hub.com, and the ability icons are © ZeniMax Online Studios, not the property of this application. The README has the same Credits section

## [0.4.0] - 2026-10-03

### Fixed
- **Phantom fourth skill line**: skill-line detection matched ability names by substring, so the Two-Handed skill *Carve* counted as an Arcanist *Fatecarver* and *Swarming Scion* as the Warden *Swarm*, giving pure Nightblades a fourth line. Names now match exactly, and at most three lines (the best supported) are reported

### Changed
- **Detail view layout**: the fight stats sit to the right of the boss name on one line; subclass lines appear beside the class abbreviation (`NB Assassination/Shadow/Herald`) only when the build borrows a line from another class; the largest resource pool is bold; the gear line uses a 25% smaller font and `5x Name` counts

### Added
- **Ability-bar icons**: the detail view draws both bars as the game's ability icons instead of names, bar 1 left and bar 2 right on one line inside a framed build card. Icons are bundled from the installed client (`data/icons/abilities`, built by `scripts/extract_ability_icons.py`; refresh after a patch with the `refresh-ability-icons` skill) and cached in memory. Hover an icon for the ability name; click it to open the skill's page on ESO-Hub (link map in `data/esohub/skills_en.json` from `scripts/generate_esohub_links.py`). Abilities without a bundled icon still show their name, and "Copy fight" keeps names. In-fight search (Ctrl+F) matches icons by ability name and highlights them like text matches. Gear set names link to their ESO-Hub set pages (hover shows the target; map in `data/esohub/sets_en.json`)

## [0.3.3] - 2026-10-03

### Added
- **New app icon**: a shaded 3D d12 (a nod to 12-player trials) on a transparent background, rendered into all icon sizes; the window icon now matches the exe icon everywhere

### Changed
- **Fight line layout**: history entries and the detail subline now read boss/mob · duration · gdps · zone · timestamp, joined by compact middots (no em dashes)

## [0.3.2] - 2026-10-03

### Removed
- **Report file creation**: per-zone `-report.txt` files are no longer written and the Reports settings are gone. Fight summaries live in the app (with in-fight search and clipboard copy); split log files are unaffected

### Added
- **Start at login** (Settings → Startup): toggle to launch ESO Log Tail when you sign in to Windows (per-user Run registry entry, no admin rights; removed on uninstall)
- **Boss-first fight lines**: history entries and the detail header read boss name, time, zone; the player who dealt the fight's first damage is marked with *
- **Crash resilience**: unhandled errors in the windowed build are logged to `crash.log` instead of terminating the app (fixes the installed app dying on settings save)

## [0.3.1] - 2026-09-30

### Fixed
- **Death counts were always 0**: player deaths arrive as `DIED` events, not `DIED_XP` (enemy deaths). Fight cards now show that fight's player deaths (validated event-for-event against a real vet Hel-Ra log); zone reports keep the cumulative count
- **Mid-session app start lost the group**: starting the app after a logging session had begun showed fights with only the players added after attach (observed as one player per fight in a 12-person trial). On attach the latest session is now replayed: its fights load into the history, the full roster/gear/abilities are known, and a **missing split file for the session is created** (existing splits are never duplicated; sessions over 768 MB fall back to a fast roster-only sweep)
- **Dark-mode readability**: the light/dark decision is now live — when Windows switches theme mid-session (auto dark mode), the fight pane, status bar, and timeline re-render with correct-contrast colors
- **Major Berserk timeline row never appeared**: live logs apply it via ability IDs 61745/263306/36973; all are now tracked
- Interrupted archives can no longer leave a corrupt file with a `.zip` name (written as `.partial`, renamed only after verification)
- Review's "Loading…" status message no longer sticks after the load finishes

### Added
- **In-fight search** (Ctrl+F): highlights every occurrence in the fight summary with a live match count; Enter cycles matches, Esc clears, and the search follows you between fights
- **Update prompt**: the app checks GitHub releases at startup (Settings → Updates) and offers Update now / Later / Skip this version; updating downloads the installer with progress and hands over to it
- **Work progress in the status bar**: byte-accurate progress while parsing reviewed logs, a busy indicator during large live catch-ups; archive and download progress share the same bar
- **Buff timeline**: Powerful Assault row; uptime % in each row label; buffs that only reached one or two people render dotted; the fight header's text uptime line is replaced by the graph when shown

## [0.3.0] - 2026-09-27

### BREAKING
- **The terminal UI (TUI) and all command-line options are removed.** ESO Log Tail is now a windowed desktop application. Existing `.BAT` launch scripts stop working; every former CLI flag has a GUI equivalent (see the "Migrating from the terminal version" section in the README).

### Added
- **Desktop GUI application** (`esolog-gui.exe`): live fight summaries, session fight history with compact/detail toggle, clipboard copy, and an "Open log for review" mode for browsing fights in split files or old logs
- **Windows installer**: wizard-style per-user setup (no admin rights) with Start Menu/Desktop shortcuts, Apps & Features registration, in-place upgrades, and clean uninstall; a portable zip is still published
- **Automatic log archiving at startup**: when `Encounter.log` has grown past a configurable threshold (default 1 GB ≈ five veteran trials) since the last archive, the app zips it to a dated archive (`Encounter-YYMMDDHHMMSS.zip`, named from the newest log entry) with a progress bar; the settings dialog includes a sizing guide (vet trial ≈ 100–300 MB, vet dungeon ≈ 25–75 MB)
- **Archive safety**: the archiver takes exclusive (deny-all-sharing) access for the whole zip and skips with a notification when ESO has the log open; archives are verified before success is reported; deleting the original after a verified archive is strictly opt-in
- **"Archive now"** manual action for archiving mid-session after closing ESO, without restarting the app
- **Log freshness display**: the status bar shows the newest log entry's date/time and a live "how long ago" counter with live/idle/stale/no-log states, derived from log content (BEGIN_LOG epoch + entry offset) rather than file timestamps
- **Settings dialog** persisted to a per-user JSON config: log path (or auto-detect), split files, reports, and archive options
- **Experimental: buff timeline strip** (off by default, Settings → Experimental): a compact per-fight timeline — one thin colored row each for Major Slayer, Major Force, Major Courage, Major Berserk, and Major Vulnerability with time tick marks; hovering a segment shows who cast it and who received it
- **Update prompt**: the app checks GitHub releases at startup (Settings → Updates to disable) and offers Update now / Later / Skip this version; updating downloads the installer with progress and hands over to it
- **Work progress in the status bar**: byte-accurate progress while parsing reviewed logs, a busy indicator during large live catch-ups, and download/archive progress share one bar

### Changed
- Analysis engine decoupled from presentation: results flow through a typed listener interface (`engine_events.AnalyzerListener`); split files and zone reports work exactly as before
- Runtime dependencies are now just `PySide6` and `platformdirs` (build-time tooling moved to `requirements-build.txt`); `click`, `colorama`, `windows-curses`, `pandas`, `openpyxl`, `requests`, and `watchdog` removed from runtime
- CI builds a single Windows job producing the installer and portable zip; macOS/Linux build jobs removed

### Removed
- `TuiDisplay` (curses UI), the Click-based CLI, and the abandoned Tauri scaffold under `gui/`

## [0.2.6] - 2026-04-12

### Added
- **Full-Screen TUI Display**: New curses-based terminal UI renders fight summaries in a compact, full-screen layout with color-coded roles, elapsed timers, and boss names
- **Fight History with Scrolling**: Ring buffer stores up to 100 past fights; scroll through history with Up/Down arrow keys and snap back to live with Home
- **Compact & Detail Views**: Toggle between compact one-line-per-player view and expanded detail view showing skill lines, ability bars, and full gear sets (Tab to toggle)
- **Role Inference Heuristic**: Automatic Tank/Healer/DPS classification based on max resource pools and healing-vs-damage output, with ability-based fallback
- **Clipboard Copy from TUI**: Press 'c' to copy the current fight summary to clipboard, formatted with role-grouped players sorted by DPS
- **Set Name Abbreviations**: Compact display of gear set names in TUI using community-standard abbreviations (e.g., Ansuul, RO, SPC, Alkosh)
- **Elapsed Timer**: Each fight header shows how long ago it ended (e.g., "35s ago", "2m 10s ago")
- **New Mythic Items**: Added Huntsman's Warmask and Pearls of Ehlnofey to mythic set list

### Changed
- **LibSets Database Updated**: Expanded gear set database from 704 to 722 sets
- **Healer Identification**: Improved healer detection — magicka-primary players are only classified as healers when their healing output exceeds their damage output

### Technical Details
- Added `TuiDisplay` class with curses initialization, color pairs, non-blocking key input, and safe addstr rendering
- Added `FightHistory` ring buffer with cursor-based scrolling (live mode at cursor=-1)
- Added `FightHistoryEntry` dataclass with `__slots__` for memory-efficient fight storage
- Added `infer_player_role()` function with resource ratio tie-breaking and skill-line fallback
- TUI renders scrollable content with clamped offsets and scroll position indicators

## [0.2.5] - 2025-01-29

### Added
- **First Damage Dealer Tracking**: New feature to identify and mark the first player to deal damage in each encounter
- **Asterisk Prefix Display**: First damage dealer's line in encounter reports now shows with an asterisk (*) prefix
- **Pet Damage Attribution**: Pet damage is properly attributed to pet owners for first damage tracking
- **Per-Encounter Reset**: First damage tracking resets correctly between encounters

### Technical Details
- Added `first_damage_dealer` and `first_damage_timestamp` fields to CombatEncounter class
- Implemented first damage detection in `_handle_combat_event()` method
- Enhanced `_display_encounter_summary()` to display asterisk prefix for first damage dealer
- Proper pet ownership attribution ensures pet damage credits the owner

## [0.2.4] - 2025-01-29

### Fixed
- **File Locking Removal**: Eliminated unnecessary file locking that could interfere with ESO's log writing process
- **Enhanced File Tailing**: Improved reliability for high-frequency log monitoring (tested up to 1ms intervals)
- **Gear Set Classification Fix**: Corrected "Tarnished Nightmare" from mythic to 5-piece set classification
- **Improved Temp File Cleanup**: Enhanced log splitting logic to prevent orphaned temporary files
- **High-Performance Monitoring**: Validated real-time processing of 48MB+ log files without data loss

### Technical Improvements
- **File Access Optimization**: Removed `threading.Lock()` from `LogFileMonitor` class for better ESO compatibility
- **Enhanced Cleanup Logic**: Improved `end_encounter()` method in `LogSplitter` to handle edge cases
- **Temp File Management**: Added conditions to delete orphaned temp files and files with minimal combat events
- **Performance Validation**: Successfully tested with simulator at 0.001-second intervals (1000Hz)

### Quality Assurance
- **High-Frequency Testing**: Validated tool performance with extreme data rates
- **Data Integrity**: Confirmed zero data loss during high-speed monitoring
- **ESO Compatibility**: Ensured tool doesn't interfere with ESO's log writing process
- **Real-World Validation**: Tested with actual encounter log data processing

## [0.2.3] - 2025-01-29

### Fixed
- **Report Buffer Management**: Fixed critical bug where all zone reports were starting with the same encounters
- **Zone-Specific Report Isolation**: Each zone report now contains only encounters from that specific zone
- **File Naming Conflicts**: Enhanced conflict resolution with content-based deduplication using MD5 hashing
- **END_LOG Inclusion**: Ensured split log files properly include END_LOG entries for complete log structure
- **Timestamp Format Consistency**: Fixed edge cases in timestamp conversion and zone start time handling

### Technical Improvements
- **Content-Based Deduplication**: Implemented MD5 hash comparison for file conflict resolution
- **Automatic Suffix Numbering**: Files with different content get automatic -1, -2, etc. suffixes
- **Report Buffer Clearing**: Proper buffer management prevents cross-zone contamination
- **Enhanced Test Coverage**: Added comprehensive tests for file naming conflicts, END_LOG inclusion, and report isolation
- **Simulator Enhancement**: Improved ESO logging simulator to better simulate real-world file I/O behavior

### Quality Assurance
- **Comprehensive Testing**: All 101 tests passing with robust validation of new features
- **Edge Case Handling**: Proper handling of zero timestamps, missing values, and file conflicts
- **Data Integrity**: Atomic file operations ensure data safety during concurrent access

## [0.2.2] - 2025-01-29

### Removed
- **Discord Copy Feature**: Removed keyboard 'c' press functionality for copying reports to clipboard with Discord formatting
- **Keyboard Input Handling**: Removed all keyboard input detection and terminal input handling
- **Clipboard Integration**: Removed pyperclip dependency and clipboard copy functionality
- **Discord Markdown Formatting**: Removed Discord-specific report formatting methods

### Technical Changes
- Removed `pynput>=1.7.6` and `pyperclip>=1.8.2` dependencies from requirements.txt
- Cleaned up Discord-related instance variables and imports
- Simplified codebase by removing unused keyboard and clipboard functionality
- Updated documentation to remove Discord copy feature references

## [0.2.1] - 2025-01-29

### Fixed
- **Timestamp Format Bug**: Fixed incorrect timestamp generation for report filenames that was causing fallback to current time
- **Zero Timestamp Handling**: Correctly handle zero timestamps (log start) in timestamp conversion
- **Zone Start Time Preservation**: Fixed bug where zone start time was being overwritten during report generation

### Technical Improvements
- Enhanced timestamp conversion logic to properly handle edge cases
- Improved file naming conflict resolution for split logs and reports
- Added comprehensive test coverage for timestamp format validation

## [0.2.0] - 2025-01-27

### Major Features
- **Combat-Based Zone Naming**: Split files and reports are now named after the zone where combat begins, not the initial zone
- **Zone-Based Report Consolidation**: Reports are consolidated per zone instead of per encounter for better organization
- **Enhanced Log File Detection**: Automatic detection of ESO log files in multiple Windows locations including OneDrive
- **Robust File Handling**: Atomic file operations with temporary files and proper cleanup for data safety

### Added
- **New Buff Tracking**: Added Lucent Echoes (LE) and Pearlescent Ward (PW) buff tracking
- **Report Saving**: Save encounter reports to files with zone-based naming
- **Auto-Split Logs**: Automatically split encounter logs into zone-specific files
- **Enhanced Diagnostics**: Comprehensive diagnostic output for troubleshooting
- **Default Behavior Explanation**: Clear explanation when no command-line arguments are provided

### Changed
- **Buff Display Format**: Removed ticks/crosses, parentheses, and pipe separators from buff status
- **Buff Labels**: Shortened to Mslayer, MForce, MCourage, PA, LE, PW
- **Duration Format**: Display fight durations in minutes:seconds format, rounded to nearest second
- **Fight Summary**: Removed "Duration:", changed "Est. DPS" to "GrpDPS", removed "Target:"
- **Discord Formatting**: Equipment display uses "5x" instead of "5pc" and "p" instead of "Perfected "
- **Vitality Display**: Always show vitality bonus without % or + symbols
- **Timestamp Handling**: Correct conversion from relative milliseconds to absolute Unix timestamps

### Fixed
- **Critical Parsing Issues**: Fixed timestamp extraction and field indexing in log entry parsing
- **Event Routing**: Added missing ZONE_CHANGED event routing to proper handlers
- **Field Indexing**: Corrected field access for UNIT_ADDED, ZONE_CHANGED, and other events
- **Combat Zone Detection**: Fixed logic to properly detect and name files after combat zone
- **File Handle Management**: Proper file closing and reopening for robust data handling
- **Race Conditions**: Added threading locks to prevent concurrent file access issues
- **Deadlock Prevention**: Fixed polling-based tailing deadlock issues

### Testing
- ✅ 76 comprehensive tests covering all functionality
- ✅ Log splitting with combat-based zone naming
- ✅ Report saving with zone-based consolidation
- ✅ Buff tracking and display formatting
- ✅ File operations and error handling
- ✅ Integration tests for complete workflows
- ✅ Regression tests for existing functionality

### Documentation
- ✅ Updated README.md with new command-line options and features
- ✅ Added comprehensive help output integration
- ✅ Updated TESTING.md with new test coverage
- ✅ Enhanced troubleshooting and usage examples

## [0.1.29] - 2025-01-26

### Added
- **Log Splitting Tests**: Comprehensive test suite for log splitting functionality (`test_log_splitting.py`)
- **Report Saving Tests**: Complete test coverage for report saving functionality (`test_report_saving.py`)
- **Integration Tests**: Full integration tests for log splitting and report saving (`test_log_splitting_integration.py`)

### Fixed
- **LogSplitter File Handling**: Fixed issue where file handles were not properly reopened after renaming
- **End Encounter Cleanup**: Fixed cleanup logic to always clear encounter state regardless of file handle status
- **Report Buffer Management**: Fixed report buffer clearing behavior in tests

### Testing
- ✅ 75 new tests covering log splitting and report saving functionality
- ✅ File operations: creation, naming, writing, closing, and cleanup
- ✅ Zone detection: zone-based file naming and difficulty handling
- ✅ Error handling: permission errors, directory creation, and edge cases
- ✅ Integration: complete workflows combining splitting and report saving
- ✅ All tests pass successfully

### Documentation
- ✅ Updated TESTING.md with new log splitting and report saving test documentation
- ✅ Added test coverage details and integration test scenarios

## [0.1.28] - 2025-01-26

### Verified
- **Damage Attribution**: Verified that damage attribution to players is working correctly
- **Pet Ownership Tracking**: Confirmed pet damage is properly attributed to their owners
- **Unit ID Matching**: Validated short/long unit ID matching for player identification
- **Combat Event Processing**: Verified damage parsing from COMBAT_EVENT entries

### Testing
- ✅ Added comprehensive damage attribution test suite (`test_damage_attribution.py`)
- ✅ Basic damage attribution to players
- ✅ Pet damage attribution to owners
- ✅ Unit ID matching between short and long formats
- ✅ Combat event damage parsing
- ✅ Multiple players damage attribution
- ✅ Edge cases: unknown units, orphaned pets
- ✅ Real log data processing validation

### Documentation
- Updated TESTING.md with damage attribution test documentation
- Added test coverage for damage attribution verification

## [0.1.27] - 2025-01-26

### Enhanced
- **Comprehensive Test Suite**: Added extensive testing for all new features and edge cases
- **Combat-Based Zone Naming**: Split files now correctly named after zone where combat begins
- **Zone-Based Report Naming**: Report files use consistent naming with split files
- **Robust Error Handling**: Improved error handling for missing zones and invalid directories
- **Edge Case Coverage**: Comprehensive testing of missing zones, invalid paths, and large files

### Technical Details
- Enhanced LogSplitter to wait for combat before renaming files
- Added current_difficulty tracking to ESOLogAnalyzer
- Implemented zone-based naming for both split files and reports
- Added comprehensive test scenarios covering all functionality
- Improved diagnostic output for better debugging

### Testing
- ✅ Combat-based zone naming for split files
- ✅ Zone-based report naming with difficulty suffixes
- ✅ Combined splitting + report saving functionality
- ✅ Regression tests on existing functionality
- ✅ Edge cases: missing zones, invalid directories, large files
- ✅ Error handling and graceful degradation

## [0.1.26] - 2025-01-26

### Enhanced
- **Zone-Based Report Naming**: Report files now use the same naming convention as split files
- **Consistent File Naming**: Reports are named `YYMMDDHHMMSS-{Zone-Name with dashes}{-vet or blank}-report.txt`
- **Difficulty Tracking**: Added difficulty tracking to ESOLogAnalyzer for accurate report naming
- **Improved Organization**: Report files are now organized by zone and difficulty, making them easier to identify

### Technical Details
- Added `current_difficulty` tracking to ESOLogAnalyzer class
- Modified `_save_report_to_file()` method to use zone-based naming logic
- Updated `_handle_zone_changed()` to track both zone name and difficulty
- Enhanced report filename generation to match split file naming convention

## [0.1.25] - 2025-01-25

### Added
- **Combat-Based Zone Naming**: Split files are now named after the first zone encountered during combat rather than the initial zone
- **Improved Split File Accuracy**: Enhanced log splitting logic to wait for combat events before determining zone names
- **Combat State Tracking**: Added tracking of combat start events to ensure accurate zone detection

### Enhanced
- **Smart Zone Detection**: Tool now waits for BEGIN_COMBAT event and uses the first subsequent ZONE_CHANGED for naming
- **Immediate File Creation**: Split files are created immediately as temporary files, then renamed when combat zone is determined
- **Robust Data Safety**: No data loss risk - files are written immediately and renamed atomically
- **Better Diagnostic Output**: Enhanced diagnostic messages for combat and zone detection events

### Technical Details
- Added combat_started flag to LogSplitter to track combat state
- Implemented immediate temporary file creation with atomic rename operation
- Modified both live tailing and replay modes to support combat-based zone detection
- Added start_combat(), handle_zone_change(), _create_temp_file(), and _rename_to_final() methods

## [0.1.24] - 2025-01-25

### Fixed
- **Critical Parsing Issue**: Fixed ESOLogEntry parsing for events without timestamps (BEGIN_COMBAT, END_COMBAT, UNIT_ADDED, etc.)
- **Missing Event Routing**: Added missing ZONE_CHANGED event routing in process_log_entry method
- **Field Indexing**: Corrected field indexing for ZONE_CHANGED events to properly extract zone name and difficulty
- **Encounter Detection**: Fixed encounter detection and player addition that was preventing report generation

### Enhanced
- **Robust Event Parsing**: Improved parsing logic to handle events with and without timestamps correctly
- **Better Error Handling**: Enhanced diagnostic output for debugging event processing issues
- **Report Generation**: Encounter reports now generate correctly in all modes

### Technical Details
- Modified ESOLogEntry.parse() to distinguish between events with timestamps and those using line numbers
- Added ZONE_CHANGED case to process_log_entry method routing
- Fixed field access for ZONE_CHANGED events (zone_name, difficulty)
- Added comprehensive debug output for event processing flow

## [0.1.23] - 2025-01-25

### Added
- **Report Saving Feature**: New `--save-reports` option to automatically save encounter reports to timestamped files
- **Custom Reports Directory**: New `--reports-dir` option to specify where report files are created
- **Timestamped Report Files**: Reports saved with format `YYMMDDHHMMSS-report.txt` based on encounter start time
- **Clean Text Output**: Report files contain clean text without ANSI color codes for easy reading

### Enhanced
- **Early Directory Validation**: Tool validates reports directory permissions before starting processing
- **Graceful Error Handling**: Clear error messages when directory creation fails, with instructions for manual creation
- **All Modes Support**: Report saving works in tail, read-all-then-stop, and read-all-then-tail modes

### Technical Details
- Added report buffering system to capture stdout output during encounter display
- Implemented ANSI color code stripping for clean text file output
- Added comprehensive directory validation with proper error handling
- Integrated report saving into existing encounter summary display system

## [0.1.22] - 2025-01-25

### Added
- **Auto-Split Logs Feature**: New `--tail-and-split` option to automatically create individual encounter files while tailing
- **Smart File Naming**: Split files named with format `YYMMDDHHMMSS-{Zone-Name with dashes}{-vet or blank}.log`
- **Zone Detection**: Automatically extracts zone name and difficulty from ZONE_CHANGED events
- **Robust File Handling**: Split files are closed when waiting and reopened for appending to prevent data loss
- **Custom Split Directory**: New `--split-dir` option to specify where split files are created

### Enhanced
- **All Modes Support**: Auto-split functionality works in tail, read-all-then-stop, and read-all-then-tail modes
- **Timestamp Accuracy**: Fixed ESOLogEntry parsing to use correct timestamps from log entries
- **Diagnostic Output**: Enhanced diagnostic mode shows split file creation and management details

### Technical Details
- Added `LogSplitter` class for managing split file creation, writing, and cleanup
- Fixed ESOLogEntry parsing to use `fields[2]` as timestamp instead of `fields[0]` (line number)
- Implemented robust file handling with `close_for_waiting()` and `reopen_for_append()` methods
- Added support for both LogFileMonitor and replay modes with auto-split functionality

## [0.1.19] - 2025-01-24

### Fixed
- **Critical Concurrency Issues**: Fixed race conditions in file monitoring that caused read-all-then-tail to fail
- **File Monitoring Reliability**: Replaced complex watchdog directory monitoring with simple, reliable file polling
- **Multiple File Confusion**: Eliminated issues where tool was monitoring multiple log files simultaneously
- **Thread Safety**: Added threading locks to prevent concurrent file access conflicts

### Changed
- **Simplified Architecture**: Replaced watchdog-based file monitoring with simple 1-second polling
- **Better Diagnostics**: Improved diagnostic output to clearly show file monitoring status
- **Removed Dependencies**: Eliminated watchdog library dependency for more reliable operation

### Technical Details
- Added `threading.Lock()` to prevent race conditions between `_process_entire_file()` and `_process_new_lines()`
- Replaced `LogFileHandler(FileSystemEventHandler)` with `LogFileMonitor` class
- Implemented `check_for_changes()` method for reliable file change detection
- Simplified main monitoring loop to use direct file polling instead of event-driven monitoring

## [0.1.17] - 2025-01-22

### Fixed
- **Major Slayer Tracking**: Added support for both ability IDs (93120 and 931200) to properly track Major Slayer buff
- **Windows Build Error**: Fixed `ModuleNotFoundError: No module named gear_set_database_optimised` by updating PyInstaller spec file
- **Nunatak Monster Set**: Added comprehensive Nunatak variations to prevent incorrect red highlighting as incomplete 5-piece set

### Changed
- Updated PyInstaller spec file to include `gear_set_database_optimized` in hidden imports
- Updated GitHub Actions workflow to use spec file instead of command-line PyInstaller
- Added gear set data files to PyInstaller datas configuration

## [0.1.14] - 2025-01-22

### Enhanced
- **CLI Consistency**: Renamed `--scan-all-then-stop` to `--read-all-then-stop` for consistency with `--read-all-then-tail`
- **Help Text**: Updated help descriptions to use "Read mode" instead of "Scan mode" for clarity

### Fixed
- **File Position Tracking**: Resolved `OSError: telling position disabled by next() call` in `--read-all-then-tail` mode
- **File Monitoring**: Improved file position tracking compatibility with watchdog file monitoring system

### Technical
- **File I/O**: Changed from `for line in f:` loop to `while True:` with `f.readline()` for proper position tracking
- **EOF Handling**: Added proper end-of-file detection for robust file processing

## [0.1.13] - 2025-01-22

### Enhanced
- **Taunt Ability Highlighting**: Added purple highlighting for taunt abilities to easily identify tanking abilities
- **Health Thresholds**: Updated health highlighting thresholds from 19k-50k to 18.5k-44.5k for better health pool identification
- **DPS Display**: Changed DPS percentage format from `(3.1%)` to `D:3.1%` for consistency with resource indicators
- **Resource Highlighting**: Bold and underline each player's highest max resource type (health, stamina, or magicka)
- **Visual Improvements**: Changed encounter summary line color from red to dark orange for better visual distinction

### Fixed
- **Color Bleeding**: Fixed purple taunt highlighting that was affecting following text color
- **Variable Scope**: Resolved UnboundLocalError for `dps_str` variable when players had no damage data
- **Error Handling**: Improved robustness for edge cases in player data processing

### Technical
- **Taunt Detection**: Comprehensive lookup for 35+ taunt abilities across all classes and weapon lines
- **ANSI Colors**: Implemented dark orange color using `\033[38;5;208m` for encounter summaries
- **Resource Styling**: Applied bold and underline styling using ANSI escape codes for highest resources

## [Unreleased] - 2025-01-22

### Major Optimization
- **Gear Set Database**: Implemented pre-build data generation system for optimal performance
- **Startup Speed**: ~10x faster startup by eliminating Excel parsing at runtime
- **Installer Size**: ~1.8MB smaller installers by removing XLSM file dependencies
- **Reliability**: Eliminated Excel file corruption and missing file issues
- **Build Process**: Added `generate_gear_data.py` pre-build step to extract gear set data

### Enhanced
- **Build Documentation**: Updated BUILD_WINDOWS.md with gear data generation requirements
- **README**: Added comprehensive build instructions and gear set update process
- **GitHub Actions**: Updated workflow to include gear data generation step
- **File Cleanup**: Removed unused LibSets_SetData.xlsx file from repository

### Technical
- **Data Generation**: `generate_gear_data.py` extracts 704 gear sets from XLSM to optimized Python structures
- **Optimized Database**: `gear_set_database_optimized.py` provides same API with pre-generated data
- **Generated Module**: `gear_set_data.py` contains optimized dictionaries for fast lookups
- **Build Integration**: All platforms now generate gear data before building executables
- **Dependency Reduction**: Removed pandas/Excel runtime dependencies from installers

## [0.1.12] - 2025-01-22

### Enhanced
- **Documentation**: Updated README with real output examples from actual encounter logs
- **Accuracy**: Fixed installer names to match actual release artifacts (.zip files)
- **Platform Support**: Added Linux support to cross-platform description
- **Output Format**: Corrected output components to reflect actual implementation

### Fixed
- **Installer Names**: Updated from fictional .exe/.dmg to actual .zip installer names
- **Output Examples**: Replaced fictional examples with real data from Coral Aerie, Selene's Web, and Vateshran Hollows
- **Feature Descriptions**: Ensured all documented features match actual implementation

### Technical
- Comprehensive documentation review and consistency verification
- Real encounter log analysis for accurate example generation
- Updated output format documentation to match current code behavior

## [0.1.11] - 2025-01-22

### Fixed
- **GitHub Actions**: Fixed automated release creation by enabling proper repository permissions
- **Release Automation**: GitHub Actions now automatically creates releases with installer artifacts
- **Workflow Reliability**: Improved workflow stability and error handling

### Technical
- Enabled "Read and write permissions" for GitHub Actions workflows
- Automated release creation now works without manual intervention
- All platform installers are automatically attached to releases

## [0.1.10] - 2025-01-22

### Fixed
- **Default Behavior**: Changed default behavior to wait for log file instead of exiting immediately
- **User Experience**: Tool now waits for encounter log file to appear by default with status updates every minute
- **Command Line Options**: Replaced `--wait-for-file` with `--no-wait` flag (inverted logic for better UX)

### Enhanced
- **Intuitive Behavior**: Users no longer need to remember special flags to wait for log files
- **Better Defaults**: More user-friendly default behavior for new users
- **Clearer Options**: Simplified command line interface with more intuitive flag names

### Technical
- Inverted wait-for-file logic to make waiting the default behavior
- Updated all documentation to reflect new default behavior
- Improved error messages and user guidance

## [0.1.9] - 2025-01-22

### Added
- **Wait for File Option**: `--wait-for-file` flag to wait for log file to appear if it doesn't exist
- **Read All Then Tail Option**: `--read-all-then-tail` flag to read entire log file from beginning then continue tailing
- **Status Updates**: Print status updates every minute while waiting for log file to appear
- **Enhanced Log File Handling**: Improved file monitoring with better error handling and user guidance

### Enhanced
- **Command Line Options**: More flexible monitoring options for different use cases
- **User Experience**: Better status messages and progress indicators
- **Documentation**: Updated README with usage examples for new options
- **Troubleshooting**: Added guidance for common file not found scenarios

### Technical
- Added `_wait_for_file()` helper function with periodic status updates
- Enhanced `LogFileHandler` class with `read_all_then_tail` parameter
- Added `_process_entire_file()` method for reading complete log files
- Improved file position tracking for seamless tailing after full read
- Updated command line interface with new flags and help text

## [0.1.8] - 2025-01-22

### Added
- **Resource Tracking**: Real-time monitoring of player maximum health, magicka, and stamina values
- **Resource Display**: Shows resource values in player build information (e.g., "M:25k S:30k H:20k")
- **Health Anomaly Detection**: Highlights unusual health values (below 19k or above 50k) in red
- **Resource Reset**: Automatic resource tracking reset between encounters for accurate per-encounter analysis

### Enhanced
- **Player Information**: More comprehensive player statistics including resource pools
- **Visual Indicators**: Color-coded health values for quick identification of unusual builds
- **Combat Analysis**: Better understanding of player builds through resource distribution

### Technical
- Added `update_resources()` and `reset_resources()` methods to PlayerInfo class
- Enhanced BEGIN_CAST event parsing to extract resource information from sourceUnitState
- Added `_parse_and_update_player_resources()` for resource data processing
- Improved resource display formatting with rounded values (e.g., "25.5k" instead of "25500")

## [0.1.7] - 2025-01-22

### Enhanced
- **Improved Log Processing**: Enhanced log file parsing and analysis capabilities
- **Better Error Handling**: Improved error handling and edge case management
- **Code Quality**: Refactored and improved code structure for better maintainability

### Technical
- Significant code improvements across multiple modules
- Enhanced database integration and set detection
- Improved analyzer performance and reliability

## [0.1.6] - 2025-01-22

### Added
- **Intelligent Auto-Detection**: Automatically detects most likely ESO log directory based on host OS (Windows, macOS, Linux)
- **Enhanced Status Messages**: Clear, informative messages about what the tool is doing and where it's looking
- **Directory Creation**: Automatically creates log directories if they don't exist
- **Easy Stalking Integration**: Comprehensive documentation and references to Easy Stalking addon for automatic logging
- **Improved User Experience**: Better guidance for users on enabling encounter logging
- **Zone Rewind Functionality**: Automatically detects and handles scenarios where the tool starts after a zone change

### Enhanced
- **Cross-Platform Detection**: Smart detection of ESO installation paths for Windows, macOS (native/Wine), and Linux (Wine)
- **Status Reporting**: Real-time feedback on log file detection and monitoring status
- **Error Handling**: Better error messages and guidance when log files aren't found
- **Documentation**: Added troubleshooting section with common issues and solutions
- **Zone Context Recovery**: Automatically recovers zone context when starting monitoring after zone changes

### Removed
- **Resource Categorization**: Removed magicka/health/stamina resource type categorization from player build displays
- **Individual Major Courage Uptime**: Removed redundant individual Major Courage uptime calculations after player reports

### Technical
- Added `_get_most_likely_log_directory()` for OS-specific path detection
- Added `_get_host_type_description()` for user-friendly OS identification
- Enhanced main function with detailed status reporting
- Improved directory and file existence checking with automatic directory creation
- Added zone history tracking with `_add_zone_to_history()` and `_rewind_to_last_zone()`
- Enhanced LogFileHandler with `_initialize_zone_history()` for startup zone detection
- Added `_process_log_file_from_position()` for efficient log file scanning
- Removed resource tracking fields and methods from PlayerInfo class
- Simplified player build display format by removing resource type categorization
- Removed individual Major Courage uptime display code from player report section

## [0.1.5] - 2025-01-22

### Added
- **Unix Timestamp Integration**: Accurate combat start times using Unix timestamps from BEGIN_LOG events
- **Group Buff Detection**: Monitors critical group buffs (Major Courage, Major Force, Major Slayer) with visual indicators
- **Individual Buff Uptime**: Tracks Major Courage uptime percentage for each player
- **Enhanced Visual Output**: Uses ✅/❌ emojis for prominent buff status display

### Enhanced
- **Combat Timing**: Fixed combat start time calculation to prioritize BEGIN_COMBAT events over BEGIN_CAST events
- **Timestamp Accuracy**: Replaced file modification time estimation with precise Unix timestamp calculations
- **Buff Tracking**: Comprehensive buff application and removal monitoring throughout encounters
- **Output Formatting**: Improved combat report layout with better visual hierarchy

### Technical
- Added `_handle_begin_log_event()` for Unix timestamp extraction
- Enhanced `get_combat_start_time_formatted()` with Unix timestamp support
- Implemented buff tracking system with uptime calculations
- Added encounter finalization protection against post-combat timestamp overrides

## [0.1.2] - 2025-01-XX

### Enhanced
- Updated skill line mappings and aliases for improved accuracy
- Enhanced skill line detection with better subclass analysis logic
- Improved readability of skill line abbreviations in combat reports

### Technical
- Refined skill line detection algorithms for better build identification
- Enhanced ability-to-skill-line mapping accuracy

## [0.1.1] - 2025-01-XX

### Fixed
- Fixed player death tracking to only count actual player deaths, not enemy deaths
- Enhanced enemy filtering to exclude environmental hazards like 'Water', 'Fire', 'Trap', etc.
- Improved target selection with better fallback logic from damage tracking to health-based selection
- Removed unnecessary blank lines in combat report output for cleaner formatting

### Enhanced
- Added comprehensive filtering for pets, corpses, and non-combat entities
- Updated gear set database to use LibSets_SetData.xlsm for more accurate set information
- Enhanced skill line detection and aliases
- Improved combat encounter tracking and reporting accuracy

### Technical
- Added cross-platform installers (Windows, macOS, Linux) via GitHub Actions
- Improved enemy tracking logic with better validation
- Enhanced error handling and edge case management

## [0.1.0] - 2025-01-XX

### Added
- Initial release of ESO Live Encounter Log Sets & Abilities Analyzer
- Real-time monitoring of ESO encounter logs
- Comprehensive player analysis with skill line detection
- Front/back bar ability tracking
- Gear set identification using LibSets database
- Zone-based reporting system
- Cross-platform support (Windows, macOS)
- Test mode with sample log replay
- Comprehensive skill line mappings based on UESP
- Support for 634+ gear sets from LibSets database

### Features
- **Player Analysis**: Extracts player names, abilities, and gear information
- **Skill Line Detection**: Analyzes equipped abilities to infer skill lines (e.g., "Herald/Assassination/Winter's")
- **Gear Set Identification**: Uses LibSets database for accurate set identification
- **Zone Tracking**: Reports zone changes and maintains player data across encounters
- **Combat Event Handling**: Proper BEGIN_COMBAT/END_COMBAT event processing
- **Real-time Monitoring**: File system watchers for live log analysis
- **Test Mode**: Replay sample logs at various speeds for testing

### Technical Improvements
- **Robust CSV Parsing**: Handles complex ESO log format with nested arrays
- **Ability Cache System**: Efficient ability ID to name mapping
- **Combat Timeout Removal**: Eliminated unreliable timeout-based combat detection
- **Explicit Event Handling**: Uses BEGIN_COMBAT/END_COMBAT events for accurate combat tracking
- **Enhanced Skill Line Detection**: Comprehensive ability-to-skill-line mappings
- **LibSets Integration**: Full gear set database integration
- **Improved Display Format**: Cleaner, more concise output format

### Dependencies
- Python 3.7+
- watchdog (file system monitoring)
- click (command-line interface)
- pandas (Excel file processing)
- openpyxl (Excel file reading)
- colorama (cross-platform colored terminal output)

### Supported Platforms
- Windows 10/11
- macOS 10.14+
- Linux (experimental)

### Known Limitations
- Ability cache dependency on ABILITY_INFO events
- Limited to sets available in LibSets database
- Cannot identify builds for anonymous players
- ESO logs track 13 gear slots (missing backup off-hand weapon slot)

### Future Enhancements
- Web interface for real-time monitoring
- Historical encounter database
- Damage/healing number parsing
- Advanced build analysis
- Integration with ESO addons

### Acknowledgments
This project builds upon excellent community resources:
- **[LibSets](https://github.com/Baertram/LibSets/tree/LibSets-reworked/LibSets)** by Baertram for gear set database
- **[ESO Log Tool](https://github.com/sheumais/logs)** by sheumais for log parsing insights
- **UESP** for authoritative skill line information
