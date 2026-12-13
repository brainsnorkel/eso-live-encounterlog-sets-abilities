### Fixed
- **Major Berserk on the timeline strip ends when the buff does** (#358): since 0.54.0 its bar could run on for the rest of the fight, and into later ones, when the log left out one of the two lines that end a cast. A fight could read 100% where the buff was up for a third of it
- **A werewolf's own Major Berserk is always on the strip** (#358): werewolf form gives it for as long as the form lasts, but the row dropped it once another player's Major Berserk faded, or never showed it if theirs was up as the form began
- **The strip lists each Major Berserk and Major Vulnerability cast once** (#358): since 0.54.0 hovering the row named the same caster and receiver twice, and the *spans* in its pop-up counted double
- **The strip's Major Force row keeps the start of a long fight** (#358): where Major Force is renewed every second on the whole group, the row could begin minutes into the fight
