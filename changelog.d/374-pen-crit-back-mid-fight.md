### Fixed
- **Pen and crit: a player who drops out and comes back during a fight keeps their buffs** (#374): the buffs they gained after they came back were left out, so their `p:` and `cd:` read too low for the rest of that fight. A debuff they cast before and after is now listed once, with its uptime from both
