### Changed
- **The tracked-effect rules are now the only source of the buff timeline's rows** (#423): seven effects used to have rows of their own, and the rule of that name did not count for the timeline. Now the rows come in the order of your rules, buffs above debuffs, and what you move, rename, change or delete in **Settings → Tracked effects** shows on the timeline. If you deleted the rule of one of those seven, such as Major Force, its row is now gone too; **Examples…** has the rule if you want it back
- **Major Berserk and Major Vulnerability are tracked-effect rules** (#423): they had a row but no rule. Your saved rules get both lines once, and both are now in the copied fight's line of effects as well
- **A new default order for the rules** (#423): the buffs and debuffs that add the most damage in trials come first, the taunt above the debuffs. Saved rules you never edited take the new order; rules you did edit keep yours
- **A buff that reached only one or two of the group is cross-hatched for every `group` rule** (#423), not only for the effects that had rows of their own

### Fixed
- **One cast is one bar on the buff timeline** (#423): Major Breach was often drawn twice for the same cast, since the game writes it under two ids, so hovering named its caster twice and the summary counted two spans. The percentages do not change
