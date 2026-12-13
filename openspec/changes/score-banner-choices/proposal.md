# Proposal: choose a run's score banner from the grabs that were not confirmed

## Why

The score banner capture keeps a picture only when the run's exact score is read off it. In three of the ten runs logged from 2026-12-05 to 2026-12-13 (Hel Ra Citadel twice, Kyne's Aegis once) the banner was on screen and the score was never read whole, so nothing was kept and every grab was deleted.

The maintainer's idea, 2026-12-13: keep the best candidates, let the user pick one, and show why the app did not think each was good enough. He set how long unchosen pictures stay: seven days.

This changes the rule of 2026-11-01 from "keep nothing that is not confirmed" to "save nothing as the banner that is not confirmed, unless the user picks it".

## What changes

- **A confirmed banner is saved as now, with no questions.**
- **After a miss, up to four pictures are kept to choose from.** Nothing pops up over the game. The status bar says so, the run's result line in the fight pane and on the Instance tab gets a **Choose a score banner…** link, and its row in the fight list ends with *banner to choose*.
- **The link opens a window** with each picture, when it was taken, and what was read against what the log says:

  ```
  Hel Ra Citadel vet · 116,058 · 13:37        No banner confirmed

  [ picture ]  7.5 s after the run ended             [Use this one]
               Not confirmed: the score was read as 11605, not 116058
               ✓ Title           Hel Ra Citadel
               ✗ Score           read 11605, expected 116058
               ✗ Time            not read, expected 13:37
               ✗ Vitality bonus  not read, expected 22000
               ✓ Revives         22/24

                                   [None of these]  [Decide later]
  ```

- **Use this one** saves the picture as the run's banner, under the usual name in the usual folder, and deletes the rest. **None of these** deletes them all. **Decide later** keeps them.
- **Pictures not chosen from are deleted after seven days**, at start and once a day while the app runs.
- **A reviewed log shows its runs' banners.** Today a run opened with *Open log for review* has no banner link at all, saved or not. The live list holds only the log's latest session, so after the next session a review is the only way back to last night's run. Without this, "the next day" would not work.
- **Hel Ra Citadel, Aetherian Archive and Sanctum Ophidia have 24 vitality, not 36.** Found on the way: the game's banner reads 22/24, 13/24 and 0/24 (Hel Ra), 15/24 (Aetherian Archive) and 0/24 (Sanctum Ophidia), and twelve logged runs of the first two never had more than 23 left. The result line reads "22/36" today, and the new window would say "expected 22/36" beside a picture that says 22/24.

## Rules

**Which grabs can be offered.** Only a grab where nothing changed over the game for half a second before it, as a confirmed one needs. Only lines read wholly in the game's own window count. The picture is cut clear of any other window, and is not offered when a window over the banner cannot be cut out. No text of a miss goes into `banner.log` that does not go there today.

**What counts as a sign of the banner.** One is enough to be offered:

| Read in the grab | Points |
|---|---|
| Score one digit out (a digit missing, extra or wrong) | 4 |
| Score two digits short, the rest unbroken (`734` of 73450) | 3 |
| Time, exactly | 3 |
| Revives, exactly (`22/24`) | 2 |
| Vitality bonus, exactly, when it is not 0 | 2 |
| The trial's name, in capitals, on a line across the game's centre: at least 70% of its letters, in runs of three or more | 4 |
| The banner's English words: Final Score, Total Time, or both Vitality and Bonus | 1 |

A grab is judged by one place in it, the one the picture is cut about: the row with the most points, with the title's added when it is right above, or the title alone when no row shows more. (The title was worth 2 at first. The review of the pull request showed an addon's timer with the run's time outweighing it, and the picture cut about the timer.)

Time, revives or bonus one digit out, and Vitality or Bonus alone, add a point beside another sign, but are no sign by themselves. A bonus of 0 is shown and adds nothing.

**Which are kept.** The most points first; of equal ones the later. Each is at least 2.5 s from those already taken, so they come from different moments. Four at most.

**The crop.** The stats row and the title above it, as for a confirmed banner, at least 20 row heights to each side of the game's centre line, because part of the row was not read. With the title alone read, the band goes down to take in the row. The row height is that of the shortest line that showed a sign of the banner, not of whatever lies on the same row (a group frame's number does).

**Where they are kept.** `banner-choices` beside `banner.log`, one folder per run, deleted outright rather than to the Recycle Bin. Never in the banner folder, which can be synced or shared.

## Measured

- Over the ten logged runs, the signs that `banner.log` can show (it has no title lines) appear inside the banner's showings and nowhere else. Two looser rules failed this and were tightened: a bonus two digits out matched "100" for a whole burst and "+15000" in the points message.
- Each of the three misses would have offered two pictures, 3 to 12 s apart, by these rules. A title read in a grab can add more; the log cannot show that.
- On seven real completion banners at 3840x2160 the crop keeps the whole banner, whether the row and title, the left piece, the right piece or the title alone was read: 1,080 to 1,986 px wide, against 1,020 to 1,088 for confirmed ones.
- The title must be in capitals, as the game writes it (added while building). An addon's panel named after the trial was read in one of the ten runs. Six real titles came out with 12% small letters at most, and every other line that held a trial's name, in that run and in 386 other screenshots, with 75% or more.

## Approaches

1. **The user picks from the best grabs (chosen).** The app never has to claim that an unconfirmed picture is right, and what went wrong can be seen.
2. **Loosen the rule and save by itself** (all but the last digit of the score, with the revives). It would have caught both Hel Ra misses, but not Kyne's Aegis. It can save a wrong picture without saying so, and it also fires 21 s before a better picture in a run that worked.
3. **Find out what covers the score and read around it.** It may yet be worth doing. The likely cause, the target's health frame over the row, cannot be proved today because no picture of a miss is kept. The kept pictures will show it.

## Not in this change

- Swapping a confirmed banner for another grab.
- A pop-up or sound after a miss.
- A setting for the seven days or the number of pictures.
- Choices after the app was closed during a capture, or when Windows has no text recognition.
- The three runs already missed: their grabs are gone.

## Calls made by the builder, open to correction

The 2.5 s gap, the points, the list row's *banner to choose*, reviewed logs showing saved banners as well, and *None of these* deleting without asking again.

## Dependencies

Checked 2026-12-13 against the review of 2026-12-11: PySide6 6.12.1 and Pillow 13.0.0 are the newest, with no new advisories. Nothing to raise, and no new dependency.
