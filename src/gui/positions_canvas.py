"""
The positions canvas (issue #214): where everyone stood at one moment of a
fight, drawn on a plain 2D canvas, with the boss bars above it and the
scrub bar the moment is chosen on. The positions window (positions_window)
holds the fight and its re-read states (fight_reread) and hands these
widgets a Scene for each moment, held still or, while it plays (#232),
for each frame.

Design: A moment, drawn directly. Nothing moves by itself: the canvas is
repainted on a step, a selection, a resize, a theme or Hide names flip, a
new text size, or a frame of playback, which only the reader's Play
starts, and a full repaint is cheap. Measured offscreen for the study
(build/positions214/paint): 60 markers with rings, noses, bodies and
numbers in 2.2 to 3.4 ms at device pixel ratio 1 and 4.7 to 7.9 ms at
ratio 2; twelve players alone 1.3 to 2.0 ms. Over every second of six real
12-player boss fights (build/positions214/window/probe_piles_out.txt)
this canvas repainted in a median 1.9 to 4.2 ms, a step of the moment cost
0.5 to 1.6 ms and the whole window's repaint 5.7 to 11.3 ms. Played back
at 200% text and ratio 2, a frame of a 284 s Lord Falgravn kill painted
the canvas in a median 5.4 ms on a busy machine, as paused, and built its
glided scene in 0.66 ms (positions_window has the measures and the frame
rate). So there is no sprite or frame cache, no QGraphicsView and no timer
here; the canvas is opaque (it fills itself first), so a frame does not
paint the panes under it again.

Playback glides, a paused moment never does (glide_state, build_scene's
glide): while the window plays, a mark moves on a straight line between
two logged samples at most GLIDE_MS apart, from the last line that wrote
its place to the next state's first, in one map frame, both on their map;
only its place moves. Paused, every mark is where its last state put it.
The window's notes say why.

One box per map frame. The log's coordinates are fractions of the map the
last MAP_CHANGED line named, so places in two frames are never joined: each
frame gets its own box, fitted once to the 2nd to 98th percentile of the
players' and bosses' places in that frame over the fight's time (#241: from
each unit's state at BEGIN_COMBAT to its last before END_COMBAT, not the
lead-in or the tail; a unit that left in the lead-in has no place in it),
padded by 12% of its longer side, with one scale for x and y and y down.
The study found the min-max box 1.2 to 2.6 times larger, empty for most of
a fight; over 121 boss fights of nine trials the fight's time alone left
most boxes within 10% of the whole range's and cut short pulls, where the
10 s lead-in is a large share, to 19 to 80% of their area (Halls of
Fabrication's Reducer and Reactor, Spiral Descender). In a fight that
crosses its room the view follows the group instead (positions_trails,
FollowView). The moment's frame is the frame of the selected unit's state,
else the one most drawn players are in. A unit whose last state is of
another frame, or far off its map (fight_reread.on_map), is not drawn: the
line under the canvas and the table say "not on this map". A drawn unit
outside the view is pinned to the canvas's edge, with a small arrow
towards where it stands, and a unit that would be under the view's
buttons is pinned just above them the same way. There is no scale or height.
Under everything lies the game's map of the place in flat grey, where it has
one (#438, positions_shade), and on that the walls of the room (#418;
positions_walls has the rules for when). A trial boss's room has a picture
made from the game's 3D models in their place (#562, positions_room).

The reader's view (#241). The wheel zooms at the pointer, a drag on no
mark pans (a press that moves under DRAG_SLOP_PX is a click), a
double-click on no mark fits again, and the window's three buttons in the
canvas's bottom right corner (−, +, Fit) do the same from the keyboard:
not the top, where the notes of the deaths near the moment run. The
view is a zoom and a shift of the box's centre in map units (in the
isometric view, of the middle of the bounds it is fitted to), applied in
projection, the one place the map becomes pixels, so the marks, the piles,
the labels, the hit test, the grid and the trails all follow it. Marks
keep their size: zooming in spreads them and breaks the piles up. It is
kept while stepping, playing and selecting, and fitted again by Fit, by
another fight read and whenever the picture's map frame changes (a map
change, or a unit selected on another map: the picture shows the
selected unit's map). Under the follow, the shift
rides along with the group's box (in the isometric view with the bounds of
the moment, and a switch between the two views leaves it as it stands;
elsewhere a switch keeps the place in the canvas's middle, and the fitted
view fitted: set_isometric).

Show's Isometric view (set_isometric; positions_tilt has the design, the
measures and what it costs) tilts the ground. The grey map, the grid, the
walls and the trails are drawn through the tilt; the marks, the badges, the
names, the icons and the pins stay upright on the places it gives them, the
marks of a kind and the icons far to near. Five things are its own. It is
fitted to where the group stands along the tilted screen's two axes, not to
the box of the view from above (box_of's bounds, projection). The trails are
painted before the players' icons, which stand on the ground the trails lie
on (paintEvent). A pile's badge hangs under its own players' icons and steps off
the others' where that is near (layout). A moved badge's dashed line and dot
are painted before the marks and the badges, and lie on no number; where they
cross a badge's box they are painted once more on it, under its players, so the
box does not hide them (_paint_pile_line, _lines_across). And a name does not
take the side of its mark where the canvas's edge pushes it back onto that
mark (_place). No icon moves for any of it. Until the reader asks for this
view the canvas works out every figure as it did before there was one.

Trails (#246) are drawn over the grid and under the notes, the badges,
the labels and the marks (over the players' icons seen from above, under
them in the isometric view): the selected unit's last 10 s by default, from
positions_trails (whose notes have the rules and the measures), clipped to
where marks may stand. The badges and the selected unit's label keep off
the trail's newest TRAIL_HEAD_RADII radii where the canvas has room, as
they keep off the marks and the notes.

Ticked units (#302, positions_ticks). The window hands the canvas the
units the reader follows, each with a colour and a stroke (set_followed).
Such a unit has its trail whoever is selected (unless Show draws the other
side's trails alone, #465), in its colour, over Every
player's grey and under the selected unit's; its name beside its mark, as
the selected unit has, with a bar of the trail's colour down the label's
left edge (the name stays in the ink: six of the eight hues are under
4.5:1 on the light canvas as text, the amber 2.2:1); and, a player, a mark
of its own, never a place in a pile, since the reader asked to see that
one. Its mark is drawn over the others of its kind, and under the kinds
drawn over that kind: a ticked boss stays under the players who stand on
it, whose marks and clicks its hexagon would take. Selected as well, it
keeps its colour: a tick is a colour, whoever is
selected. The double stroke is the trail again down its middle, DOUBLE_GAP
of its width, in the canvas's colour, over all but its oldest, thinnest
stretch (the last quarter of a 10 s trail, what is over 22 s old of the
whole fight's), which is one line as any trail's is, and only where the
trail is a solid line: the second pass is solid, and would rub out what
lies between a gap's dashes. A ticked boss's name,
drawn beside it already, takes the bar. A ticked add is drawn though Show
leaves adds out (build_scene's *kept*): the tick is the narrower choice,
and with adds off the picture then shows the few the reader follows.

Piles. A group stands close, and a marker's radius grows with the text
size (it must hold '12') while the canvas does not, so numbered players
whose markers overlap by over a quarter (closer than PILE_SHARE radii)
are drawn as one badge that lists them, at their mean place, with a dashed
line to it when the badge had to move. The selected player is never piled,
nor a ticked one. Over six boss fights this gathered 2 to 61% of the
players' seconds at 100%
text (Chimera's split the most) and 32 to 90% at 200%, where unpiled
numbers covered each other (the study's critique counted 18 to 82% piled
at 200% with a tighter rule). Badges and labels keep off the players,
bosses, notes and other badges where the canvas has room (_avoid), and
cover least where it has none; a boss's name is never hidden. In the
isometric view, where a piled player has an icon, a badge hangs under its
own players' icons (_under) and, among the spots that cover no more of all
those, takes one off the players' icons where that is at most
BADGE_REACH_PX further (_avoid's *soft*).

A player in a badge (#556, draw_member) is their role's icon
(gui.role_icons), their number under it, a short bar of their health and,
right under the bar, a line in the shield's colour as long as their damage
shield is of their full health. Until then it was their mark's shape, the
number in it, and the bar, with no word of the shield, which a player in a
badge had 52% of the time. Six ways to show the icon were drawn over real
moments and measured over three whole boss fights, and the maintainer chose
the icon in the place of the shape. A raid's badge, twelve in two rows, is
128 x 72 px at 100% text, 1.29 times what it was. With the icon over the
shape it was 1.5 times as large and with the players set in groups by role
1.44 times, and a badge of that size leapt aside more often (positions_tilt
has what this one does);
with the icon beside the number a row of six was 182 px wide; and a number of
two digits set in the icon's corner took a tenth out of a tank's or a
healer's. The shield's line lies in the gap to the next row, so no badge is
taller for it. A member's whole cell is theirs to click, and a badge stands on
whole pixels of the screen (_put).

A player with an icon of their own (gui.player_icons, issue #384) has it
above their mark, as the raid addons draw it over a character's head: as
wide as the body, below the mark only where the top of the canvas would cut
it. The mark itself is untouched, since its number is the key to the table.
Seen from above the icon is under everything but the ground, the walls and
the addons' markers, and nothing keeps off it, so no label or badge moves for
it; in both views a click finds it after every mark. At 20 px
instead of 16 the faces competed with the marks, and one lying between two
players read as the wrong one's more easily. So 16 is the size until the
reader picks a bigger one in Show (ICON_SIZES, #465), which grows the icon
alone, away from its mark and kept whole at the canvas's sides. At the top it
goes below the mark, and in a picture too low for that, over the mark and
under it as drawn: at 200% text the canvas's least height (CANVAS_LEAST,
which does not grow with the text) had up to 7 px of an icon cut off at 3
times and 71 px at 4 (#492's review). Nine in ten of
the addon's pictures are 32 px square, so past twice the size at 100% text
they are drawn larger than they are and look soft. A big icon that moves is
therefore kept at ICON_KEPT_PX and stretched as it is painted: a frame at 3
times the size, 200% text and a pixel ratio of 2 is 147 KB, and twelve icons'
frames did not fit player_icons' cache and were drawn anew all the time (four
random twelves of the addon's moving icons, the icons' share of a frame: 99th
percentile 129 to 193 ms, and 1.2 to 5.1 ms kept small). 4 times was added
once the reader had tried 2 times in the game. A still icon at 4 times, 200%
text and a pixel ratio of 2 is 256 px square, 262 KB, so a group's twelve
fit the 16 MB cache; a moving one is kept small as at 3 times. At 3 times the size an icon is
nine times the area, and 16 times at 4, so a press on one is a drag's until
it is let go, and only then a click on its player. Seen from above a piled
player has none: a row of them in the badge made it half as tall again. In the
isometric view a piled player
has theirs over their own place, and the icons are see-through (ICON_OPACITY)
and painted over the trails. None moves for a badge (icon_boxes): the badge,
which is drawn over them, hangs under its own players' and steps off the
others' where that is near. No name keeps off an icon in either view. Icons
move only while the fight plays, on the frames that play it. In that view,
paused, the pointer at rest on a stack of icons brings each of them up whole
(#555, positions_stacks).

The picked buff (#678, set_buff; replay_buffs has what it is for). Its icon
stands over each numbered player who has it, as wide as their body, in an
outline of the colour of the player who gave it: single, or double where the
hues have run out, as a ticked unit's trail is. The maintainer chose it from
four looks drawn over real moments, and left out the giver's number, which was
on it there: the table names them. The icon lies on the canvas's own colour,
since the game's are partly see-through. A copy with no giver to show, most
often the player's own, has a hairline in the muted ink instead. Without one it
ran into the page: in the dark theme 33 to 100% of an icon's edge, by icon, is
under 3:1 on it, in the light one up to 44%. It says nothing of its own: a dead
player, and one not seen for a while, have the icon as the marks given say, as
strong as anyone's, and who is not drawn has none.

Players stand closer than their icons are large, so while a buff is picked they
share a badge from BUFF_PILE_SHARE radii, 2.3, which is where two icons side by
side clear each other. Measured over four boss fights of two veteran trials
with everyone given the buff, on a canvas of 627 x 690 at 100% text, seen from
above and in brackets in the isometric view:

    ===========================================  ===============  ===============
    of the icons of players on their own         Sanity's Edge    Rockgrove
    ===========================================  ===============  ===============
    on another icon, badges from 1.5 radii       10%    (15%)     14%    (24%)
    the same, from 2.3                           2%     (4%)      6%     (5%)
    on a mark, a ring or an icon, always above   19%    (28%)     20%    (29%)
    the same, with another side to go to         1.4%   (3.5%)    3.1%   (5.0%)
    ===========================================  ===============  ===============

(The first two at a moment a second with nobody selected, the others at five a
second with one player selected; the last counts a mark to the end of a full
shield's arc, the one before it to the ring of health.)

The badges do nothing for a player who stands right above another, whose mark is
where the other's icon goes, nor for a boss's mark, a ticked player's or the
selected one's, which no badge holds. To join everyone whose icon would lie on a
neighbour as well left 65 and 60% of the players on their own in place of 85 and
83% (47 and 36% of 75 and 63%), and a picture of badges no longer says where
people stand. So the icon goes below the mark there, or beside it
(_place_buffs): placed afresh at each of those moments, 21 to 30% of the
time, and with no side free, 6 to 10% of the time at 200% text, it lay under
the marks, where it hides no number and no ring. (Those two are of still
pictures; what they are while a fight plays is in the table below.)

The side it keeps. Placed afresh at every frame, on the first free side, an
icon changes sides as often as players join and leave the badges: 255 to 429
times a minute over the whole group against 176 to 422, on the four fights
above, everyone given the buff and the moments five a second, which misses
the changes between them. Played at 30 frames a second on two real fights
with Major Slayer picked (Lokkestiiz, 107 s, and Z'Maja, 183 s, three to
four players on their own at a time), one such icon changed sides 57 and 62
times a minute, and over half of those stays (60 and 54%) were under a
quarter of a second: it flickered. So while the fight plays (set_moving)
the canvas remembers each icon's side from one layout to the next, and an
icon:

- keeps a side for BUFF_DWELL_MS of the reader's time after taking it, so it
  does not flicker: that many ms of the fight times the speed it plays at,
  since at five times the speed a second of the fight is a fifth of one on
  the screen;
- after that keeps it while nothing lies deeper in it than BUFF_KEEP_SHARE of
  its width: under the edge of a mark that walks by it loses little, since
  the marks are painted over it. Past that it takes the first free side,
  above first, as an icon placed afresh does;
- goes back above, the place a reader looks for it, once that is free with
  BUFF_BACK_SHARE of its width to spare all round, and not sooner, or two
  players side by side would send it back and forth;
- and leaves at once, within its stay too, a note or the view's buttons,
  which do not walk on, and a place the canvas has no room for.

A still picture is placed afresh, as before: every layout while the fight
does not play, so the moment, a zoom, a resize, a tick, the selection or the
other view each give every icon its first free side. Nothing flickers
there, the reader studies the picture, and the fight's time stands still,
so a stay counted in it would never end (a review found an icon left under a
mark after a zoom so). Play goes on from the still picture's sides. A jump
back while it plays places afresh too.

What that gave on the two fights played at the fight's own speed, seen from
above and in brackets in the isometric view, at 100% text:

    ===========================  ================  ==============  ================
    of a lone player's icon      changes a minute  under a second  on a thing
    ===========================  ================  ==============  ================
    afresh at every frame        57, 62 (54, 54)   91, 87%         1.5, 2.8% (3, 5%)
    kept while its side is free  26, 37 (29, 23)   78, 78%         1.3, 2.3% (3, 4%)
    as it is                     10, 9 (9, 7)      none            7, 10% (12, 12%)
    always above                 none              none            16, 20% (23, 28%)
    ===========================  ================  ==============  ================

(Lokkestiiz first. 'Under a second': the share of the changes that came
within a second of the one before. 'On a thing': the share of its time it
touches another's mark or icon at all. At 200% text, as it is, on Z'Maja: 10
changes a minute and 18%. At five times the speed, on Z'Maja: 5 changes a
minute of the reader's time, one of the 9 within a second of the last, and
14%.) The memory is the canvas's own and not the moment's: while a fight
plays, a moment reached by playing and the same one reached by a jump can
have an icon on two different sides, both of them free enough; paused, it is
the moment's alone. It is forgotten with the buff, for a player who joins a
badge or loses the buff, and with the view's reset (reset_view: another
fight, another map frame, and Fit, after which the icons of a playing fight
may change sides once).

In a badge each place has room for the icon over its member, whether they have
the buff or not, so that a badge keeps its size as the buff comes and goes: 20 px
a row at 100% text. Badges and names keep off the icon of a player on their own as
they do off the mark (_extent). The players' own icons are not drawn while a buff
is picked, since they stand where its icon goes, and so there is no stack of them
to point at either: the pointer on a badge then has the hover text of the player
there. It finds a player by the buff's icon as by their own. All this costs 0.1
to 0.4 ms of a repaint's 2 to 3, and nothing with no buff picked: the picture is
then what it was, to the byte, over 480 crowds at each of three pixel ratios.

Meaning rides on shape, number, arc length and stroke, never on colour
alone, and every mark is in neutral ink. The role hexes are the very
hexes of health 'good', heal, health 'critical', damage and shield
(measured: light T #1565c0 is the recap's shield, D #c62828 its critical
health and damage), so a marker coloured by role would say 'DPS = critical
health'; a badge's role icons are in the ink for the same reason. A player
with a row in the fight table is a role shape filled with the pane's text
ink, holding the row's number in the Base colour (16.1:1 light, 11.4:1
dark): a tank's shield, their icon's own, a healer's cross, its arms broader
than their icon's, and a circle for damage, since a sword holds no number
(#556; the first two were a square and a diamond, which had to be learned).
The number font is the application
font at 0.78, bold, in a radius of scaled_px(8): '12' needs 5.9 to 6.5 px at 100% text
and 12.2 to 14.1 px at 200%, and the radius is 8 and 16 px there. Health
is the length of a ring arc clockwise from 12 o'clock, in the death
recap's four health steps, over a decorative 13% track: the steps' closest
pair under deuteranopia is CIEDE2000 2.2 (light), so the length carries the
value and the colour only repeats it. Shield is an outer arc in the
recap's shield colour, capped at a full turn of the maximum health, 3 px
wide and a pixel clear of the health's ring (shield_ring). At 2 px and
touching the ring, as it was until #556, it read as the ring's own edge; of
2, 2.5 and 3 px drawn side by side at their true size in both themes, 3 px is
the one seen as an arc of its own. The selection's ring runs a pixel clear of
it (select_ring): where it was, 9 px past the body, it took a third of the
arc at 100% text. The nose shows facing in text ink at 75%
(7.1:1), the heading taken modulo 2π with the facing vector (-sin h, -cos h), y down; it is facing, not travel
(the survey: players face their travel in under half their moving steps).
It ends where the arc does, and on the arc, as it is for 45% of the players on
their own who have a shield, it was a patch of 2.3:1 on the blue (dark 1.5:1);
so there it has a clear rim (NOSE_RIM_PX), and stands out a fifth more for it
(609 of them in four fights, the median of their strongest pixels' CIELAB
difference: 46 against 39, dark 36 against 29).

What is round the players on their own is painted first, for all of them, and
their bodies after that, each with a clear pixel round it that ends at the
player's own ring of health (paintEvent, draw_body). Painted one whole mark
after another, the arc of one lay on the number of the next.
How many of the players on their own had more than that share covered, over
four fights, a moment each second: 12,273 seen from above, and in brackets
10,744 in the isometric view (2026-12-29; 'one by one': whole marks, with the
wider arc):

    ================================  ===========  ===========  ===========
    covered                           before #556  one by one   rings first
    ================================  ===========  ===========  ===========
    over half of the number           112  (98)    151 (138)      6   (0)
    over a quarter of the health      206 (199)    280 (235)    658 (664)
    over a quarter of the shield      218 (149)    239 (165)    484 (375)
    ================================  ===========  ===========  ===========

The number is what says who a player is, and a ring with a quarter of it
hidden still has its colour and, most often, its end.

Gaps in the log are marked, never faded. With text ink at 45% a number
on the body reads 3.36:1 (light) and a 30% body 2.12:1, under the app's
4.5:1 and 3:1 floors, so: a unit whose last state is over STALE_MS old is
hollow with a dashed outline; over LOST_MS, hollow and dotted with its
number in muted ink (6.05:1 and 5.22:1); dead, it is hollow in muted ink
with a cross in the recap's damage red, a player's behind their shape
(DEAD_CROSS), and its number stays in full ink. A tank's shield and a
healer's cross have a thin whole outline in both steps, in the ink and then
in the muted ink: dashed or dotted, at this size, each fell apart into loose
strokes. In a badge an icon is hollow the same way, and a dead player's is
grey over the red cross. Dead is health 0 (the rule the engine counts deaths
by since #221), and for a player also a death the fight counts, from its
moment until their health next rises (still_dead): the log can write a dead
player's health above 0. A regeneration tick written in the death's own
millisecond after the DIED line kept one player at 631 health for the 17 s
they lay dead, and a mechanic's DIED line carries the health before the
kill; over 1,585 deaths in 9 trial splits, 7 were not at 0 at their own
moment, the moment a death's Positions link opens at. Gaps over
0.5 s are 0.5 to 15.9% of a fight, by log (the study), hence the two
steps. A unit's age counts from the last line that wrote it (the
reader's seen), not from when its state began: the log writes a unit
standing still again and again unchanged (state_age has the measures),
and the table says 'last seen 6 s ago'. Adds keep their own
clock: an add's last line is not its death
(62% of an add's life lies in gaps over 1 s), so a hostile unit is drawn
while its last state is under FORGET_MS old, as a cross for DEAD_ADD_MS
after a state at health 0, then not at all.

The portals (#568). Players in a boss's portal fight in a second world on the
same ground, and the log writes their places among the others' (portals has
which and how it is known). A unit inside stands in a violet pool with a rim,
under its whole mark (draw_pool); a badge of players inside has the rim for its
outline, and no badge holds players of both worlds, who cannot reach each
other. Where the marks of one inside and one outside would lie on each other,
the one inside has a badge alone, so that neither number is hidden: in 1 to 5%
of the time players were inside, over 38 pulls in Cloudrest and 15 in Sunspire,
up to 9% at 200% text. An enemy inside has the pool too. The pool adds to a
mark and takes nothing from it: dashed, dotted, hollow and crossed each mean
something here already and are as they were, on the pool. Three looks were
drawn over a real Z'Maja pull in both themes and both views. The mark in violet
instead of the ink said it by colour alone; the mark faded had its number under
the contrast the gaps in the log are not faded for, below. The pool is a shape
as well as a colour. On it the least contrast is that of the health's last step
in the dark theme, 3.1:1, and the muted ink of a dotted outline has 3.5:1; the
numbers of a mark are on its body. Those of a badge are on its ground, which
stays the surface's for that: on the pool's a greyed one had 3.5:1. The rim is
7.0:1 and 5.8:1 on the surface.

Taleria's Deluge (#605). Where a player exploded with it a circle lies on the
ground for BLAST_MS, as wide as the explosion reached (deluge), with who it was
and how many it hit and killed. The hits themselves are over in a millisecond,
which a replay at speed never stops at. The circle is under all that moves, in a
blue tint a little see-through, and goes out over its last BLAST_OUT_MS. An
addon's marker lies on the tint: under it a white one had about 3:1 left of
9:1 and more. The rim lies over the marker. None is
drawn when it is not certain who it was. Where circles lie on each other the
ground is tinted once. The tint is not the rim's blue: the floor of Taleria's
room is a mid tone that marks have 3.6:1 on (positions_room), and that blue, at
0.2 to 0.3, left the health's ring 2.5:1. Every mark has 3:1 on the tint's own
blue, so it has that on any mix of it with a floor it has 3:1 on, and the tint
can be twice as strong. The rim is 5.7:1 and 6.2:1 on the surface, and it and
the words tell the circle from the water in that room, which is blue too.

The colours. Ink and muted are the fight pane's (fight_render._theme);
health, shield and damage the death recap's (death_render._THEMES), all
pinned by test_palette. New here, keyed {False: light, True: dark} and
measured on the windows11 Base (#ffffff, #2d2d2d): the hostile red of the
adds, 6.65:1 and 4.70:1, the boss's, 10.30:1 and 6.03:1, and the portal's
violet, 7.04:1 and 5.82:1, nearer magenta than the trails' own violet. The
canvas reads light or dark from its palette's background at paint, as the
timeline strip does, so a theme switch needs only a repaint.

The scrub bar is a QSlider so a screen reader meets a slider with a value
(whole seconds into the fight); Qt gives a QAbstractSlider subclass no
value text at all, and a value text of '1:50.0' would need an accessible
interface made in Python, which crashed at exit in the GUI survey, so the
moment in words is its description. It takes the focus with a mark of its
own: Qt's focus frame (PE_FrameFocusRect) draws a 6,000 px tint over a
100x60 rect in the Fusion style.
"""

from __future__ import annotations

import math
from bisect import bisect_left, bisect_right
from typing import NamedTuple

from PySide6.QtCore import (
    QEvent,
    QLineF,
    QPoint,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    Signal,
)
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetricsF,
    QGuiApplication,
    QImage,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
    QPolygonF,
    QTransform,
)
from PySide6.QtWidgets import QSizePolicy, QSlider, QStyle, QToolTip, QWidget

import deluge
from fight_locator import BOSS, COMPANION, ENEMY, GROUP, OTHER, PET, PLAYER, SELF
from fight_reread import UNKNOWN_MAP, on_map
from gui import player_icons, role_icons
from gui import positions_stacks as stacks
from gui import positions_tilt as tilt
from gui import positions_trails as trails
from gui import positions_walls as room_walls
from gui.death_render import _THEMES as _RECAP_THEMES
from gui.fight_render import _theme as _pane_theme
from gui.name_mask import NO_MASK, mask_image, stand_in
from gui.plain_text import plain_tip
from gui.text_size import scale as text_scale
from gui.text_size import scaled_px

# A player's kinds in the locator's unit table
PLAYER_KINDS = (SELF, GROUP, PLAYER)
# The kinds whose places the box of a frame is fitted to
FIT_KINDS = PLAYER_KINDS + (BOSS,)

# How a unit is drawn (UnitAt.mark)
MARK_PLAYER = "player"        # a row of the fight table: a numbered role shape
MARK_LOOSE = "loose"          # a player with no row (no build, not grouped): small hollow circle
MARK_BOSS = "boss"            # a hexagon with its health and its name
MARK_ADD = "add"              # a hostile unit: a small triangle pointing where it faces
MARK_PET = "pet"              # a player's pet: a small hollow dot
MARK_COMPANION = "companion"  # a small 'C'
MARK_OTHER = "other"          # a unit neither hostile nor a player's: a grey '+'
MARK_UNKNOWN = "unknown"      # a unit the log never announced: a grey '+'
# The two sides, of which Show can draw the trails alone (#465); a unit the log
# never announced, or one neither hostile nor a player's, is of neither
FRIENDLY_MARKS = frozenset((MARK_PLAYER, MARK_LOOSE, MARK_PET, MARK_COMPANION))
ENEMY_MARKS = frozenset((MARK_BOSS, MARK_ADD))
# The marks the Show menu turns on and off, and which start on
SHOWN_BY_DEFAULT = {MARK_ADD: True, MARK_PET: False, MARK_COMPANION: False,
                    MARK_UNKNOWN: False, MARK_OTHER: False}

# Where a unit is at the moment (UnitAt.where)
DRAWN = "drawn"
OTHER_MAP = "other map"   # its last state is of another map frame
OFF_MAP = "off map"       # far off its map: another zone or instance
NOT_YET = "not yet"       # no state at or before the moment
GONE = "gone"             # an add (pet, ...) whose last state is too old to draw
LEFT = "left"             # past its window: left the zone, removed, or its id handed on
HIDDEN = "hidden"         # a kind the Show menu leaves out
# How it looks (UnitAt.look)
ALIVE, DEAD, STALE, LOST = "alive", "dead", "stale", "lost"

STALE_MS = 1_000       # no state for longer: dashed (the study's 1 s)
LOST_MS = 5_000        # longer still: dotted, the number muted (the study's 5 s)
FORGET_MS = 15_000     # an add, a pet or an unannounced unit is drawn this long after its last state
DEAD_ADD_MS = 2_000    # an add at health 0 is a cross this long, then gone
# The deaths noted on the canvas: this long before the moment to this long after
NOTES_BEFORE_MS = 4_000
NOTES_AFTER_MS = 3_000
NOTES_MAX = 5          # lines of notes at most; more are counted
# A player whose health reaches 0 this long before the death the fight counts
# is dead of it already (#446): over a veteran Captain Vrol kill's 23 deaths
# the health came to 0 up to 227 ms before the death's own line
DEATH_AHEAD_MS = 1_000
# A player's dps at the moment (#446): the mean of the last this many whole
# seconds of their damage (recent_dps)
RATE_WINDOW_S = 5
# While the window plays the fight back (#232), a mark glides between two
# logged places at most this far apart (glide_state)
GLIDE_MS = 1_000
# The fit: these percentiles of the places, padded by this share of the longer side
FIT_LOW, FIT_HIGH, FIT_PAD = 0.02, 0.98, 0.12
# The isometric view's padding, of the longer side on the ground along the
# screen's own two axes: the least of those tried at which that view pinned a
# player to the canvas's edge no more often than the view from above did, in
# each of three boss fights (positions_tilt has the measures)
TILT_PAD = 0.2
MIN_SIDE = 0.01        # a box never narrower than this share of the map
CANVAS_LEAST = (320, 260)  # the canvas's floor in pixels; it does not grow with the text
BOSS_ROWS_MAX = 3      # the boss bars' lines at most (BossBars)

# Marker geometry at 100% text, in pixels (scaled_px)
RADIUS_PX = 8          # a player's body
RING_GAP_PX = 3.5      # the health ring's radius past the body
RING_WIDTH_PX = 2.5
SHIELD_GAP_PX = 1      # the shield's arc past the health ring's outer edge (#556)
SHIELD_WIDTH_PX = 3
# What a label or a badge keeps off, past the body (_extent). A badge may
# cover the last of the arc's 3 px, and at most 3 of 5 px at 160% text and 3.5
# of 6 at 190%: kept off all of it, badges leapt 23.8 and 23.3 times a minute,
# the icons at 2 and 4 times, and 13.8 seen from above, where they leap 22.4,
# 21.3 and 12.5 (positions_tilt)
MARK_REACH_PX = 6.5
NOSE_GAP_PX = 4.5
NOSE_LENGTH_PX = 5
NOSE_HALF_PX = 3.2
NOSE_RIM_PX = 1        # the clear rim of a nose that lies on the shield's arc
SELECT_GAP_PX = 9      # the selection ring's radius past a boss's body; a player's: select_ring
SELECT_WIDTH_PX = 2    # that ring's width, at every text size
# The player's icon's nearest edge past the body: clear of that ring from 140%
# text up, and below that the ring's outermost pixel lies over the icon's foot
ICON_GAP_PX = 11
ICON_RADII = 2         # its side, in the body's radii: as wide as the body
ICON_KEPT_PX = 64      # a moving icon's frames are kept no wider, in the screen's own pixels
ICON_SIZES = (100, 150, 200, 300, 400)   # Show's sizes of it (#465), % of that; the first the default
# How strong a player's icon is painted in the isometric view (positions_tilt),
# where the icons of a group stand behind one another: enough of the icon
# behind, and of the ground, comes through a big one, and the icon is still
# the player's own picture. The selected player's is painted in full. A muted
# icon's 0.65 (player_icons.MUTED_OPACITY) is in its picture already
ICON_OPACITY = 0.7
# The pool under the mark of a unit in a boss's portal (#568): its rim's
# width, how far that is clear of what is round the mark, and how much of
# the rim's colour the pool itself has, on the surface's
PORTAL_RIM_PX = 2
PORTAL_GAP_PX = 1
PORTAL_TINT = 0.22
# An explosion of Taleria's Deluge (#605): how long its circle stays, over how
# much of that at the end it goes out, its rim, how strong its tint is, and the
# corners of the polygon it is drawn as
BLAST_MS = 10_000
BLAST_OUT_MS = 3_000
BLAST_RIM_PX = 2
BLAST_TINT = 0.6
BLAST_CORNERS = 120
NUMBER_SCALE = 0.78    # the number's size against the application font
NUMBER_MOST_PX = 9.4   # and at most this, at 100% text: 9 pt at that scale is 9.36 px
NUMBER_RIM_PX = 2      # the clear rim of a number and an icon that lie on a line
# How far a dead player's red cross reaches each way from the middle of their
# mark, in radii of the body. It lies behind their shape, which hides its
# middle: of the red seen when it was over a circle, 1.05 long, two thirds are
# seen of a tank's or a damage dealer's with one digit, and nearly all of a
# healer's with two
DEAD_CROSS = 1.3
BOSS_SCALE = 1.55      # a boss's hexagon against a player's body
ADD_SCALE = 0.52
SMALL_SCALE = 0.42     # pets, '+' marks
LOOSE_SCALE = 0.6
# Players closer than this many radii, their markers overlapping by over a
# quarter, make a pile, drawn as one badge listing them, this many a row
PILE_SHARE = 1.5
PILE_PER_ROW = 6
# A player in a badge (#556): their role's icon, as wide as a body, under it
# their number and then, this far past the body, the bar of their health with
# the line of their damage shield right under that. What is left to the next
# player, beside and below
PILE_BAR_PX = 9.5
PILE_BAR_HEIGHT_PX = 3
PILE_SHIELD_PX = 2
PILE_GAP_PX = 4
PILE_UNDER_PX = 8      # twice: the number's line, and the bar's
# The picked buff (#678): while one is picked, players closer than this many
# radii share a badge; its icon's outline, single and double; the clear pixel
# between it and what is round its player's mark; and in a badge what a place
# has over its member for it, past the icon, and how far it is from the role's
BUFF_PILE_SHARE = 2.3
BUFF_LINE_PX = 2
BUFF_DOUBLE = 1.5       # the double one is this many times as wide as the single one
BUFF_GAP_PX = 1
# The side an icon keeps (see the module): how deep in another thing it may
# lie and stay, and the room round the place above before it goes back there,
# both as shares of its width; and the time of the fight it stays at least
BUFF_KEEP_SHARE = 0.5
BUFF_BACK_SHARE = 0.5
BUFF_DWELL_MS = 1000
BUFF_ROW_PX = 4
BUFF_ROLE_GAP_PX = 3
TRACK_ALPHA = 0.13     # the health ring's track: decorative
NOSE_ALPHA = 0.75
GRID_ALPHA = 0.06      # the faint grid: decorative, a reference for movement, not a scale
GRID_STEPS = (0.0001, 0.0002, 0.0005, 0.001, 0.002, 0.005, 0.01, 0.02, 0.05, 0.1, 0.2, 0.5)
# The reader's view (#241): zoomed this much at most and least against the
# fitted box, a wheel notch or a button press this much, and a drag this
# many pixels before it pans (less is a click)
ZOOM_MIN, ZOOM_MAX = 0.5, 32.0
ZOOM_STEP = 1.25
BUTTON_ZOOM = 1.5
DRAG_SLOP_PX = 4
# A shift under this, in shares of the map, is no move of the reader's but
# what a zoom in and out again leaves of its arithmetic (about 1e-17). A pixel
# is over 1e-7 at the closest zoom of the least box on a canvas 2,400 px wide
SHIFT_NONE = 1e-9
BADGE_DOT_PX = 2.5     # the dot where the players of a badge that moved aside stand
# In the isometric view a badge that has to move keeps off the players' icons
# where that is not far (_avoid's *soft*; positions_tilt has the measures). A
# whole icon under it weighs as this many pixels of its way from its players'
# place, a part of one by its share, at 100% text: so the same at every size
# of the icons
BADGE_ICON_WAY_PX = 85
# And it goes at most this many pixels further for the icons than the marks
# alone would have sent it, at 100% text. Set for the icons' sake, at a
# price: a badge leaps over 100 px more often than with no rule for the
# icons at all (positions_tilt has both, at each of three sizes of them)
BADGE_REACH_PX = 40
# A trail's widths (positions_trails): the selected unit's from its mark's
# ring width at its newest to this at its oldest, Every player's thinner;
# a gap's or a jump's dashes and dots never thinner than GAP_LEAST_PX
TRAIL_WIDEST_PX, TRAIL_THINNEST_PX = RING_WIDTH_PX, 1.0
TRAIL_EVERY_WIDEST_PX = 1.5
GAP_LEAST_PX = 1.5
# The bare surface beside a ticked unit's trail on a grey map, each side. It is
# drawn without antialiasing and with plain joins, which at one pixel of a pale
# tone does not show: along 1,400 points that takes 1 ms, smooth and round 6
EDGE_PX = 1.0
TRAIL_DASHES = {trails.DASHED: [3.0, 2.5], trails.DOTTED: [0.01, 2.4]}  # in pen widths
# The selected trail's newest end that labels and badges keep off, in radii
TRAIL_HEAD_RADII = 3.0
# A ticked unit's double stroke (#302): the share of the trail's width its
# middle is drawn over again in the canvas's colour, and the least width
# the trail then has, so each of the two lines left is a pixel or more.
# The oldest taper band is left out: it stays the one thin line every
# trail ends in. At this width it was the cost of the stroke: along a
# whole trial fight (235 s, 1,400 points) one doubled trail took 14 ms to
# paint against a plain one's 0.2, and five of them 71 ms a frame of 33
DOUBLE_GAP = 0.4
DOUBLE_LEAST_PX = 3.5
# The bar of a ticked unit's colour down its label's left edge
LABEL_BAR_PX = 4

# What puts away the icons of a stack (#555) with the pointer still on it, as it
# does a hover text; a step, a zoom and the like come through update()
ENDS_STACK = frozenset((QEvent.Leave, QEvent.Hide, QEvent.Resize, QEvent.WindowDeactivate,
                        QEvent.MouseButtonPress, QEvent.MouseButtonDblClick, QEvent.PaletteChange))

# New colours, keyed {False: light, True: dark}; measured in the module notes
HOSTILE_COLORS = {False: "#a8322d", True: "#ef6f6c"}
BOSS_COLORS = {False: "#7a1f1b", True: "#ff8a80"}
PORTAL_COLORS = {False: "#8e24aa", True: "#d08cff"}
BLAST_COLORS = {False: "#1565c0", True: "#64b5f6"}
BLAST_GROUNDS = {False: "#9ad4ff", True: "#0a4696"}     # its tint of the ground


def is_dark(widget) -> bool:
    """Whether *widget* is drawn in the dark theme: its background's
    lightness, read at paint, as the timeline strip reads it."""
    return widget.palette().color(widget.backgroundRole()).lightness() < 128


def colors(dark: bool, base=None) -> dict:
    """The canvas's colours for a theme, as QColors: ink, muted, base (the
    surface; *base* when given, the palette's), health (four steps),
    shield, damage, hostile, boss, blast, and the decorative track, nose and grid
    inks."""
    pane, recap = _pane_theme(dark), _RECAP_THEMES[bool(dark)]
    ink = QColor(pane["text"])

    def faded(alpha):
        color = QColor(ink)
        color.setAlphaF(alpha)
        return color
    base = QColor(base) if base is not None else QColor("#2d2d2d" if dark else "#ffffff")
    portal = QColor(PORTAL_COLORS[bool(dark)])
    pool = QColor.fromRgbF(*(PORTAL_TINT * over + (1 - PORTAL_TINT) * under for over, under in
                             zip(portal.getRgbF()[:3], base.getRgbF()[:3])))
    return {"ink": ink, "muted": QColor(pane["muted"]), "base": base, "portal": portal, "pool": pool,
            "blast": QColor(BLAST_COLORS[bool(dark)]), "blast_ground": QColor(BLAST_GROUNDS[bool(dark)]),
            "health": tuple(QColor(c) for c in recap["health"]),
            "shield": QColor(recap["shield"]), "damage": QColor(recap["damage"]),
            "hostile": QColor(HOSTILE_COLORS[bool(dark)]), "boss": QColor(BOSS_COLORS[bool(dark)]),
            "track": faded(TRACK_ALPHA), "nose": faded(NOSE_ALPHA), "grid": faded(GRID_ALPHA)}


def share_text(value: int, maximum: int) -> str:
    """A share as the window writes it: '42%', '<1%' for a sliver above 0
    (a boss held at 1 health of 17 million), '' with no maximum."""
    if maximum <= 0:
        return ""
    share = round(100 * max(0, value) / maximum)
    return "<1%" if value > 0 and share == 0 else f"{share}%"


def health_color(colours: dict, fraction: float) -> QColor:
    """The death recap's step for a share of health: over 75%, 50%, 25%,
    else the last."""
    good, hurt, low, critical = colours["health"]
    return (good if fraction > 0.75 else hurt if fraction > 0.5
            else low if fraction > 0.25 else critical)


# ------------------------------------------------------------ the moment --

class Roster(NamedTuple):
    """What the window reads of its fight entry for the canvas: each
    player row's number (1-based, companions skipped), role and name, by
    the row's unit id; the deaths as (moment ms, unit id, name, ability,
    killer), by time; the moment the fight starts (*start_ms*, the
    locator's, or None); and each player row's damage by the second
    (*damage*, unit id -> Seconds of all their damage), from which their
    dps at a moment is worked out (#446)."""
    numbers: dict
    roles: dict
    names: dict
    deaths: tuple
    start_ms: int | None = None
    damage: dict | None = None


EMPTY_ROSTER = Roster({}, {}, {}, ())


def roster_of(entry) -> Roster:
    """The Roster of a fight entry. The moment of a death is the locator's
    start plus the recap's time into the fight (ms since BEGIN_LOG, the
    reader's clock). Never writes into the entry: the engine owns it."""
    numbers, roles, names, damage = {}, {}, {}, {}
    for p in getattr(entry, "players", None) or []:
        if p.get("companion"):
            continue
        unit_id = str(p.get("unit_id") or "")
        if not unit_id or unit_id in numbers:
            continue
        numbers[unit_id] = len(numbers) + 1
        roles[unit_id] = str(p.get("role") or "")
        names[unit_id] = str(p.get("name") or "")
        damage[unit_id] = seconds_of((p.get("damage") or {}).get("series") or ())
    locator = getattr(entry, "locator", None)
    deaths = []
    if locator is not None:
        for recap in getattr(entry, "death_recaps", None) or []:
            deaths.append((locator.start_ms + int(recap.get("time_ms") or 0),
                           str(recap.get("unit_id") or ""), str(recap.get("name") or ""),
                           str(recap.get("ability") or ""), str(recap.get("killer") or "")))
    return Roster(numbers, roles, names, tuple(sorted(deaths, key=lambda d: d[0])),
                  locator.start_ms if locator is not None else None, damage)


class Seconds(NamedTuple):
    """A player's damage by the second, as the fight entry keeps it (the
    'series' of their 'damage': each second of the log, from *starts*, its
    start in whole ms into the fight, which is the log's second and not the
    fight's, so anywhere within one), with the running total before each
    (*before*, one longer), for recent_dps's sums. In ms, so the bounds
    compare exactly: in seconds, 6.3 - 6 is 0.2999..."""
    starts: list
    before: list


def seconds_of(series) -> Seconds:
    """A damage series ([t, damage] pairs in time order) as Seconds."""
    starts, before = [], [0]
    for t, damage in series:
        starts.append(round(float(t) * 1000))
        before.append(before[-1] + int(damage))
    return Seconds(starts, before)


def recent_dps(seconds: Seconds | None, into_ms: int) -> float | None:
    """A player's dps at *into_ms* into the fight (#446): their damage in
    the last RATE_WINDOW_S of the log's whole seconds that were over by
    the moment, per second; over the seconds there have been, while the
    fight is younger. None before the fight's first whole second; after
    its end it falls to 0 as the seconds pass. A second still under way is
    left out, since its figure is the whole second's and would hold damage
    dealt after the moment: the figure is up to a second behind. These are
    the DPS graph's seconds (damage_stats.per_second puts each at its
    nearest second of the fight) and its 5 s average
    (damage_stats.smoothed_dps), whose point for the same five sits at
    their middle, 2.5 to 3.5 s before the moment: the graph centres its
    window, the table can only look back. (Taken by the nearest second
    instead, the last one counted could end half a second after the
    moment: the review of #482.)"""
    if into_ms < 1000:
        return None
    if seconds is None or not seconds.starts:
        return 0.0
    now = int(into_ms)
    span = min(RATE_WINDOW_S, now // 1000)
    # The seconds over by the moment, start + 1 s <= now, and begun after
    # the span's start, start + 1 s > now - span
    hi = bisect_right(seconds.starts, now - 1000)
    lo = bisect_right(seconds.starts, now - 1000 - span * 1000)
    return (seconds.before[hi] - seconds.before[lo]) / span


class UnitAt(NamedTuple):
    """A unit at the moment. *key*: its selection key (unit_key_of);
    *unit_key*: FightUnit.key, or an unannounced unit's id; *mark*: how it
    is drawn; *number* and *role*: its fight-table row's; *name*: as the
    fight names it, unmasked; *state*: its last state at or before the
    moment (fight_reread.State) or None; *age*: that state's age in ms;
    *where* and *look*: see the constants; *seen*: whether it has a state
    anywhere in the range; *until*: the end of its window, if it has one;
    *death*: a dead player's death the fight counts, as (ms into the
    fight, ability, killer), or None (#446); *dps*: a player row's dps at
    the moment (recent_dps), or None. The window adds the rest for the
    table (#446, gui.positions_hits): *hps*, a healer's healing done at
    the moment, or None; *taken*, the Totals of what hit and healed a
    player row in the window, or None; *held*, whether those are a dead
    player's, kept at their death. *inside*: whether it is in a boss's
    portal at the moment (fight_reread.FightStates.inside, #568)."""
    key: str
    unit_key: str
    mark: str
    number: int | None
    role: str
    name: str
    state: object
    age: int | None
    where: str
    look: str
    seen: bool = True
    until: int | None = None
    death: tuple | None = None
    dps: float | None = None
    hps: float | None = None
    taken: object = None
    held: bool = False
    inside: bool = False


class Note(NamedTuple):
    """A death near the moment: *offset_ms* from the moment, *number* of
    the player who died (or None), their *name* (unmasked), the *ability*
    and the *killer*."""
    offset_ms: int
    number: int | None
    name: str
    ability: str
    killer: str


class Blast(NamedTuple):
    """An explosion of Taleria's Deluge the moment still shows (#605): the
    place (*x*, *y*) and its *reach*, in shares of the map; the player's
    *number* (or None) and *name* (unmasked); how many others it *hit* and
    *killed*; and how much is *left* of its circle, 1 to 0."""
    x: float
    y: float
    reach: float
    number: int | None
    name: str
    hit: int
    killed: int
    left: float


class BuffMark(NamedTuple):
    """How the picked buff stands on one unit (#678, replay_buffs): the
    icon's *outline*, the colour of the player who gave the copy shown, or
    None for the icon alone; *double*, whether the outline is the double
    stroke, as a ticked unit's trail past the hues is (positions_ticks)."""
    outline: QColor | None
    double: bool = False


class Scene(NamedTuple):
    """What the canvas draws for one moment *t* (ms since BEGIN_LOG):
    the map *frame* and its *frame_name*, the fitted *box* (x0, x1, y0,
    y1) or None, every *unit* (players in number order, players with no
    row, bosses, then the rest), the death *notes* and the *selected*
    key. *bounds*: what the isometric view is fitted to in place of the
    box, where the same places stand along the tilted screen's two axes
    (positions_tilt.Fit); None for a scene made with a box alone, whose
    four corners that view then fits. *moving*: whether the box and the
    bounds are the moment's own, and the next moment's are others: in a
    map frame where the view follows the group (build_scene's *follow*),
    or one with no fit of its own. The reader's shift is then the way from
    the group's middle, in either view (PositionsCanvas.set_isometric).
    *blasts*: the explosions to show (Blast)."""
    t: int
    frame: int
    frame_name: str
    box: tuple | None
    units: tuple
    notes: tuple
    selected: str | None
    bounds: tuple | None = None
    moving: bool = False
    blasts: tuple = ()


def unit_key_of(track) -> str:
    """A track's selection key: a player's or companion's key (the
    'unit_id' of their fight-table row), a monster's key and arrival (its
    unit id can name several units in turn), an unannounced unit's id
    after '?'."""
    unit = track.unit
    if unit is None:
        return "?" + str(track.ids[0])
    if unit.kind in PLAYER_KINDS or unit.kind == COMPANION:
        return unit.key
    return f"{unit.key}@{unit.since_ms}"


def _mark_of(track, numbers) -> str:
    unit = track.unit
    if unit is None:
        return MARK_UNKNOWN
    kind = unit.kind
    if kind in PLAYER_KINDS:
        return MARK_PLAYER if unit.key in numbers else MARK_LOOSE
    return {BOSS: MARK_BOSS, ENEMY: MARK_ADD, PET: MARK_PET, COMPANION: MARK_COMPANION,
            OTHER: MARK_OTHER}.get(kind, MARK_OTHER)


def state_age(state, t: int) -> int:
    """How long before *t* the unit was last known to be as *state* says:
    since the last line that wrote it (the reader's seen), 0 when one wrote
    it at or after *t*. Counted from when the state began, a unit standing
    still at full pools would age though the log keeps writing it: over
    seven boss fights of Kyne's Aegis and Sanity's Edge, 1.4 to 19% of the
    players' seconds in the fight had a state over STALE_MS old, and 25 to
    88% of those had a line within the second; in Sanity's Edge's three
    lead-ins 38 to 49% did, and every one had."""
    return max(0, t - min(state.seen, t))


IN_PORTAL = "in the portal"   # in the hover and the table's State


def age_words(unit) -> str:
    """The gap in words: 'last seen 6 s ago' (state_age)."""
    return f"last seen {(unit.age or 0) // 1000} s ago"


def look_of(state, age) -> str:
    """ALIVE, DEAD (health 0), STALE or LOST by the state's age."""
    if state is None:
        return LOST
    if state.health <= 0 and state.health_max > 0:
        return DEAD
    if age > LOST_MS:
        return LOST
    if age > STALE_MS:
        return STALE
    return ALIVE


def still_dead(track, died_at: int, t: int) -> bool:
    """Whether a player the fight counts dead at *died_at* is still dead at
    *t*: no state from the death's own to the moment's has more health than
    the one before it. A revive raises the health; a corpse's stale figures
    repeat or fall, and its own healing tick, which writes magicka and
    stamina both at 0 of a pool (the engine's rule since #221,
    esolog_tail._corpse_pools), is no revive."""
    first, last = track.at(died_at), track.at(t)
    if last < 0:
        return False
    health, magicka, stamina = track.health, track.magicka, track.stamina
    magicka_max, stamina_max = track.magicka_max, track.stamina_max
    for k in range(max(first, 0) + 1, last + 1):
        if health[k] > health[k - 1] and not (magicka[k] == 0 < magicka_max[k]
                                               and stamina[k] == 0 < stamina_max[k]):
            return False
    return True


def fit_boxes(states) -> dict:
    """Frame index -> what its view is fitted to (box_of: a
    positions_tilt.Fit, the box for the view from above and the bounds for
    the isometric view), from the players' and bosses' places in that frame
    over the fight's time, from the state each unit was in at BEGIN_COMBAT
    to its last before END_COMBAT (see the module); a frame seen only in the
    lead-in or the tail is fitted to its places there."""
    start, end = getattr(states, "start_ms", None), getattr(states, "end_ms", None)
    fight: dict = {}
    anywhere: dict = {}
    for track in states.tracks:
        unit = track.unit
        if unit is None or unit.kind not in FIT_KINDS:
            continue
        first = max(0, track.at(start)) if start is not None else 0
        last = track.at(end) if end is not None else len(track) - 1
        until = getattr(unit, "until_ms", None)
        if start is not None and until is not None and until < start:
            last = -1  # it left in the lead-in: no place in the fight
        for index, (x, y, frame) in enumerate(zip(track.x, track.y, track.frame)):
            if not on_map(x, y):
                continue
            for places in ((fight,) if first <= index <= last else ()) + (anywhere,):
                xs, ys = places.setdefault(frame, ([], []))
                xs.append(x)
                ys.append(y)
    return {frame: box_of(*(fight.get(frame) or anywhere[frame])) for frame in anywhere}


def box_of(xs, ys) -> tilt.Fit:
    """What a view is fitted to for the places (*xs*, *ys*), a
    positions_tilt.Fit. Its box (x0, x1, y0, y1), for the view from above:
    the FIT_LOW to FIT_HIGH percentiles of the places along the map's two
    axes, padded by FIT_PAD of the longer side. Its bounds, for the
    isometric view: the same percentiles of the same places along the
    tilted screen's two axes, padded by TILT_PAD (positions_tilt.bounds_of,
    and the module there for why not the box's corners)."""
    bounds = tilt.bounds_of(xs, ys, FIT_LOW, FIT_HIGH, TILT_PAD, MIN_SIDE)
    xs, ys = sorted(xs), sorted(ys)

    def share(values, q):
        return values[int(q * (len(values) - 1))]
    x0, x1 = share(xs, FIT_LOW), share(xs, FIT_HIGH)
    y0, y1 = share(ys, FIT_LOW), share(ys, FIT_HIGH)
    side = max(x1 - x0, y1 - y0, MIN_SIDE)
    pad = FIT_PAD * side
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    half_w, half_h = max(x1 - x0, MIN_SIDE) / 2 + pad, max(y1 - y0, MIN_SIDE) / 2 + pad
    return tilt.Fit((cx - half_w, cx + half_w, cy - half_h, cy + half_h), bounds)


def map_change_times(states) -> tuple:
    """The time each map frame after the first begins: its first state's,
    the earliest over every track (a track's frames only go up)."""
    times = []
    for frame in range(1, len(states.frames)):
        first = None
        for track in states.tracks:
            column = track.frame
            index = bisect_left(column, frame)
            if index < len(column) and column[index] == frame:
                at = track.t[index]
                first = at if first is None else min(first, at)
        if first is not None:
            times.append(first)
    return tuple(times)


def glide_state(track, state, t: int):
    """*state*, the track's last at or before *t*, placed where the unit
    is drawn at *t* while the window plays (see the module): on the
    straight line from the last line that wrote it (its seen) to the next
    state's first, when those two samples are GLIDE_MS or less apart, in
    one map frame and both on their map; else *state* itself, as paused.
    Only the place moves: the health, the pools and the heading stay the
    last sample's."""
    seen = state.seen
    if t <= seen:
        return state  # a line wrote it at or after the moment: it stood there
    index = track.at(t) + 1
    if index >= len(track):
        return state
    later = track.t[index]
    if later - seen > GLIDE_MS or track.frame[index] != state.frame:
        return state
    x, y = track.x[index], track.y[index]
    if not (on_map(state.x, state.y) and on_map(x, y)):
        return state
    share = (t - seen) / (later - seen)
    return state._replace(x=state.x + (x - state.x) * share, y=state.y + (y - state.y) * share)


def build_scene(states, roster: Roster, t: int, selected: str | None = None,
                shown: dict | None = None, boxes: dict | None = None,
                glide: bool = False, follow=None, kept=frozenset()) -> Scene:
    """The Scene of moment *t*: every unit with its last state, where it
    is and how it looks (see the module), the moment's frame and box, and
    the deaths near it. *shown*: the Show menu's marks on or off
    (SHOWN_BY_DEFAULT); *boxes*: fit_boxes(states), computed when None;
    *glide*: while the window plays, each place as glide_state gives it,
    never when paused; *follow*: a positions_trails.FollowView, whose fit
    of the moment (its box, and the isometric view's bounds) is the scene's
    in a frame where the view follows the group, a scene that says it is
    *moving*; *kept*: the names of the
    adds drawn though *shown* leaves adds out, the ticked ones (#302)."""
    shown = SHOWN_BY_DEFAULT if shown is None else shown
    boxes = fit_boxes(states) if boxes is None else boxes
    moment = states.moment(t)
    if glide:
        moment = [(track, glide_state(track, state, t), age) for track, state, age in moment]
    last = {id(track): (state, state_age(state, t)) for track, state, _age in moment}
    numbers = roster.numbers
    # Each player's latest death the fight counts, at or before the moment
    # (the roster's deaths are in time order), and their next within
    # DEATH_AHEAD_MS
    died, coming = {}, {}
    for death in roster.deaths:
        if death[0] <= t:
            died[death[1]] = death
        elif death[0] <= t + DEATH_AHEAD_MS:
            coming.setdefault(death[1], death)
    start = roster.start_ms
    seconds = roster.damage or {}

    def player_look(track, state, age):
        """(look, death): look_of, and DEAD from a counted death until a
        revive (see the module), the log writing a dead player's health
        above 0; and that death, else None. A track is walked from the
        death once a scene (still_dead), the look and the death both from
        it."""
        key = track.unit.key if track is not None else None
        if state is not None and key in died and still_dead(track, died[key][0], t):
            return DEAD, died[key]
        return look_of(state, age), None

    def death_of(key, look, counted):
        """A dead player's death: the one counted while they stay dead of
        it, else their next, which their health came to 0 for
        (DEATH_AHEAD_MS); as (ms into the fight, ability, killer)."""
        if look != DEAD or start is None:
            return None
        death = counted or coming.get(key)
        return None if death is None else (death[0] - start, death[3], death[4])

    players, loose, bosses, rest = {}, [], [], []
    for track in states.tracks:
        mark = _mark_of(track, numbers)
        state, age = last.get(id(track), (None, None))
        unit = track.unit
        name = unit.name if unit is not None else ""
        item = (track, mark, state, age, name)
        if mark == MARK_PLAYER:
            players[unit.key] = item
        elif mark == MARK_LOOSE:
            loose.append(item)
        elif mark == MARK_BOSS:
            bosses.append(item)
        else:
            rest.append(item)

    ordered = []
    for unit_id, number in sorted(numbers.items(), key=lambda kv: kv[1]):
        track, _mark, state, age, name = players.get(unit_id, (None, MARK_PLAYER, None, None, ""))
        until = track.unit.until_ms if track is not None else None
        look, counted = player_look(track, state, age)
        dps = recent_dps(seconds.get(unit_id), t - start) if start is not None else None
        ordered.append(UnitAt(unit_id, unit_id, MARK_PLAYER, number, roster.roles.get(unit_id, ""),
                              roster.names.get(unit_id) or name, state, age, NOT_YET,
                              look, track is not None, until, death_of(unit_id, look, counted),
                              dps, inside=track is not None and states.inside(track, t)))
    for track, mark, state, age, name in loose + bosses + rest:
        unit = track.unit
        unit_key = unit.key if unit is not None else str(track.ids[0])
        look, counted = (player_look(track, state, age) if mark == MARK_LOOSE
                         else (look_of(state, age), None))
        ordered.append(UnitAt(unit_key_of(track), unit_key, mark, None, "", name, state, age,
                              NOT_YET, look, True,
                              unit.until_ms if unit is not None else None,
                              death_of(unit_key, look, counted) if mark == MARK_LOOSE else None,
                              inside=states.inside(track, t)))

    frame = _frame_of([u for u in ordered if u.until is None or t <= u.until], selected)
    units = tuple(unit._replace(where=_where(unit, frame, shown, t, kept)) for unit in ordered)
    fit = follow.box_at(frame, t) if follow is not None else None
    moving = fit is not None
    if fit is None:
        fit = boxes.get(frame)
    if fit is None:
        drawn = [u.state for u in units if u.where == DRAWN]
        fit = box_of([s.x for s in drawn], [s.y for s in drawn]) if drawn else None
        moving = fit is not None    # of the units drawn at this moment
    box, bounds = (fit.box, fit.bounds) if fit is not None else (None, None)
    frames = getattr(states, "frames", ())
    here = frames[frame] if 0 <= frame < len(frames) else UNKNOWN_MAP
    return Scene(t, frame, here.name, box, units, notes_at(roster, t), selected, bounds, moving,
                 blasts_at(states, roster, t) if here.map_id == deluge.MAP else ())


def _frame_of(units, selected) -> int:
    """The moment's frame: the selected unit's, else the one most players
    with a place on their map are in (the latest such frame on a tie),
    else the bosses', else the latest state's."""
    for unit in units:
        if unit.key == selected and unit.state is not None:
            return unit.state.frame
    for marks in ((MARK_PLAYER, MARK_LOOSE), (MARK_BOSS,)):
        counts: dict = {}
        for unit in units:
            if unit.mark in marks and unit.state is not None and on_map(unit.state.x, unit.state.y):
                count, latest = counts.get(unit.state.frame, (0, 0))
                counts[unit.state.frame] = (count + 1, max(latest, unit.state.t))
        if counts:
            return max(counts, key=lambda frame: counts[frame])
    states = [unit.state for unit in units if unit.state is not None]
    return max(states, key=lambda s: s.t).frame if states else 0


def _where(unit: UnitAt, frame: int, shown: dict, t: int, kept=frozenset()) -> str:
    state = unit.state
    # *kept* holds the names as a tick keeps them, trimmed
    # (positions_ticks.identity)
    if unit.mark in shown and not shown[unit.mark] and not (
            unit.mark == MARK_ADD and str(unit.name or "").strip() in kept):
        return HIDDEN
    if state is None:
        return NOT_YET
    if unit.until is not None and t > unit.until:
        return LEFT
    if unit.mark in (MARK_ADD, MARK_PET, MARK_UNKNOWN, MARK_OTHER) and (
            unit.age > FORGET_MS or (unit.look == DEAD and unit.age > DEAD_ADD_MS)):
        return GONE
    if state.frame != frame:
        return OTHER_MAP
    if not on_map(state.x, state.y):
        return OFF_MAP
    return DRAWN


def notes_at(roster: Roster, t: int) -> tuple:
    """The deaths from NOTES_BEFORE_MS before *t* to NOTES_AFTER_MS after
    it, oldest first."""
    return tuple(Note(at - t, roster.numbers.get(unit_id), name, ability, killer)
                 for at, unit_id, name, ability, killer in roster.deaths
                 if -NOTES_BEFORE_MS <= at - t <= NOTES_AFTER_MS)


def blasts_at(states, roster: Roster, t: int) -> tuple:
    """The explosions of Taleria's Deluge to show at *t* (Blast), the latest
    last. A player with no row has the name of their mark."""
    now = [each for each in getattr(states, "deluge", ()) if 0 <= t - each.t < BLAST_MS]
    names = {unit.key: unit.name for unit in states.locator.units} if now else {}
    names.update(roster.names)
    return tuple(Blast(each.x, each.y, deluge.REACH_M / deluge.MAP_M, roster.numbers.get(each.unit),
                       names.get(each.unit, ""), len(each.hit), len(each.killed),
                       min(1.0, (BLAST_MS - (t - each.t)) / BLAST_OUT_MS)) for each in now)


def blast_text(blast: Blast, names=NO_MASK) -> str:
    """'Deluge: 7 @Ayla, 8 hit, 2 killed'"""
    who = " ".join(part for part in (str(blast.number or ""), names.text(blast.name)) if part)
    killed = f", {blast.killed} killed" if blast.killed else ""
    return f"Deluge: {who or 'a player'}, {blast.hit or 'nobody'} hit{killed}"


def offset_text(offset_ms: int) -> str:
    """'-0.4 s', '+0.6 s'."""
    tenths = round(offset_ms / 100)
    return f"{'-' if tenths < 0 else '+'}{abs(tenths) / 10:.1f} s"


def note_text(note: Note, names=NO_MASK) -> str:
    """'8 died: Grievous Pulse (Lord Falgravn)': the player by number,
    else by name through the Hide names mask; the killer through it too,
    which passes every enemy and hides a player (a PvP log), as the death
    recap does."""
    who = str(note.number) if note.number is not None else (names.text(note.name) or "Someone")
    killer = names.text(note.killer)
    what = f"{note.ability} ({killer})" if note.ability and killer else note.ability or killer
    return f"{who} died: {what}" if what else f"{who} died"


# --------------------------------------------------------------- drawing --

def role_path(cx: float, cy: float, r: float, role: str) -> QPainterPath:
    """A player's body, which holds their number: a tank's shield (their
    role's icon, grown), a healer's cross (theirs, the arms across broad
    enough for two digits), a circle for anyone else. The shape carries the
    role, not the colour. None reaches over 1.25 radii from the middle."""
    if role == "T":
        side = 2.528 * r
        return role_icons.placed("T", cx - side / 2, cy - side * 7.9 / role_icons.GRID, side)
    path = QPainterPath()
    if role == "H":
        # How far the arms reach, and half the breadth of those across and up
        a, across, up = 1.08 * r, 0.54 * r, 0.4 * r
        path.addRect(QRectF(cx - a, cy - across, 2 * a, 2 * across))
        upright = QPainterPath()
        upright.addRect(QRectF(cx - up, cy - a, 2 * up, 2 * a))
        return path.united(upright)
    path.addEllipse(QPointF(cx, cy), r, r)
    return path


def hexagon_path(cx: float, cy: float, r: float) -> QPainterPath:
    path = QPainterPath()
    path.addPolygon(QPolygonF([QPointF(cx + r * math.cos(a), cy + r * math.sin(a))
                               for a in (k * math.pi / 3 + math.pi / 6 for k in range(7))]))
    return path


def facing(heading: float) -> tuple[float, float]:
    """The unit vector a heading faces, y down: (-sin h, -cos h), h taken
    modulo 2π (the log writes -π to 2π)."""
    h = float(heading) % (2 * math.pi)
    return -math.sin(h), -math.cos(h)


def number_font(base: QFont) -> QFont:
    """The font of a marker's number: *base* at NUMBER_SCALE, bold, and no
    larger than NUMBER_MOST_PX, since a mark grows with the text size and not
    with the system's font. In a font of 11 pt, common on Linux, 4 to 7% of
    two digits lay off a healer's cross, and in a badge the number touched a
    tank's icon."""
    font = QFont(base)
    font.setBold(True)
    most = NUMBER_MOST_PX * text_scale()
    if base.pointSizeF() > 0:
        screen = QGuiApplication.primaryScreen()
        inch = screen.logicalDotsPerInchY() if screen is not None else 96
        font.setPointSizeF(min(base.pointSizeF() * NUMBER_SCALE, most * 72 / inch))
    else:
        font.setPixelSize(max(6, round(min(base.pixelSize() * NUMBER_SCALE, most))))
    return font


def _pen(color, width: float, style=Qt.SolidLine) -> QPen:
    pen = QPen(color, width)
    pen.setStyle(style)
    pen.setCapStyle(Qt.FlatCap)
    pen.setJoinStyle(Qt.MiterJoin)
    return pen


def _strong(color: QColor, share: float) -> QColor:
    """*color*, that much of it over what is under it."""
    seen = QColor(color)
    seen.setAlphaF(share)
    return seen


def draw_ring(painter: QPainter, cx: float, cy: float, radius: float, width: float,
              fraction: float, color, track=None) -> None:
    """An arc of *fraction* of a turn clockwise from 12 o'clock, over a
    full *track* ring when one is given."""
    rect = QRectF(cx - radius, cy - radius, 2 * radius, 2 * radius)
    painter.setBrush(Qt.NoBrush)
    if track is not None:
        painter.setPen(_pen(track, width))
        painter.drawEllipse(rect)
    fraction = max(0.0, min(1.0, fraction))
    if fraction > 0:
        painter.setPen(_pen(color, width))
        painter.drawArc(rect, 90 * 16, -round(fraction * 360 * 16))


def draw_nose(painter: QPainter, cx: float, cy: float, gap: float, heading: float,
              length: float, half: float, color, turn=None, grown: float = 0.0) -> None:
    """A small triangle *gap* past the centre, pointing where the unit
    faces; *turn*: the isometric view's turn of that direction
    (positions_tilt.turned), None seen from above; *grown*: that much larger
    all round."""
    fx, fy = facing(heading)
    if turn is not None:
        fx, fy = turn(fx, fy)
    px, py = -fy, fx
    base = QPointF(cx + fx * gap, cy + fy * gap)
    tip = QPointF(cx + fx * (gap + length), cy + fy * (gap + length))
    painter.setPen(_pen(color, 2 * grown) if grown else Qt.NoPen)
    painter.setBrush(color)
    painter.drawPolygon(QPolygonF([QPointF(base.x() + px * half, base.y() + py * half), tip,
                                   QPointF(base.x() - px * half, base.y() - py * half)]))


def _on_arc(r: float, heading: float, shield: float, turn=None) -> bool:
    """Whether the nose of a player who faces *heading* lies on the arc of
    their damage shield (a share of their full health)."""
    fx, fy = facing(heading)
    if turn is not None:
        fx, fy = turn(fx, fy)
    at = math.atan2(fx, -fy) / (2 * math.pi) % 1.0   # clockwise from 12 o'clock, in turns
    near = (scaled_px(NOSE_HALF_PX) + scaled_px(NOSE_RIM_PX)) / shield_ring(r)[0] / (2 * math.pi)
    return at <= shield + near or at >= 1.0 - near


def draw_cross(painter: QPainter, cx: float, cy: float, k: float, color, width: float) -> None:
    pen = _pen(color, width)
    pen.setCapStyle(Qt.RoundCap)
    painter.setPen(pen)
    painter.drawLine(QPointF(cx - k, cy - k), QPointF(cx + k, cy + k))
    painter.drawLine(QPointF(cx - k, cy + k), QPointF(cx + k, cy - k))


# Round a number that lies on a line, NUMBER_RIM_PX of the surface: the number
# drawn in its colour this many ways about its place
_ROUND = tuple((math.cos(k * math.pi / 6), math.sin(k * math.pi / 6)) for k in range(12))


def _draw_number(painter: QPainter, cx: float, cy: float, r: float, text: str, color,
                 halo=None) -> None:
    """A marker's number about (*cx*, *cy*); *halo*: the colour of a rim that
    keeps what is under it off its digits, None for none."""
    box = QRectF(cx - r * 1.6, cy - r, 3.2 * r, 2 * r)
    if halo is not None:
        painter.setPen(halo)
        rim = scaled_px(NUMBER_RIM_PX)
        for dx, dy in _ROUND:
            painter.drawText(box.translated(dx * rim, dy * rim), Qt.AlignCenter, text)
    painter.setPen(color)
    painter.drawText(box, Qt.AlignCenter, text)


def shield_ring(r: float) -> tuple[float, float]:
    """(the radius, the width) of the arc of a player's damage shield, clear
    of their health ring by SHIELD_GAP_PX: the two are two at a glance."""
    width = scaled_px(SHIELD_WIDTH_PX)
    inner = r + scaled_px(RING_GAP_PX) + scaled_px(RING_WIDTH_PX) / 2 + scaled_px(SHIELD_GAP_PX)
    return inner + width / 2, width


def health_ring_edge(r: float) -> float:
    """The inner radius of the ring of health round a body of radius *r*."""
    return r + scaled_px(RING_GAP_PX) - scaled_px(RING_WIDTH_PX) / 2


def select_ring(r: float) -> float:
    """The radius of the ring round the selected player's mark: a pixel
    clear of their shield's arc."""
    radius, width = shield_ring(r)
    return radius + width / 2 + 1 + SELECT_WIDTH_PX / 2


def draw_rings(painter: QPainter, colours: dict, cx: float, cy: float, r: float, look: str,
               health: float | None, shield: float, heading: float | None, selected: bool = False,
               turn=None) -> None:
    """What is round a player's body (draw_body) on a mark of its own: the
    health ring and the shield arc, the nose, and the selection ring.
    *health* and *shield* are shares of the maximum health (None: not
    known); *turn*: draw_nose's."""
    if look in (ALIVE, STALE):
        nose = (r + scaled_px(NOSE_GAP_PX), heading, scaled_px(NOSE_LENGTH_PX), scaled_px(NOSE_HALF_PX))
        if health is not None and shield > 0:
            draw_ring(painter, cx, cy, *shield_ring(r), min(1.0, shield), colours["shield"])
            if heading is not None and _on_arc(r, heading, shield, turn):
                draw_nose(painter, cx, cy, *nose, colours["base"], turn, scaled_px(NOSE_RIM_PX))
        if health is not None:
            draw_ring(painter, cx, cy, r + scaled_px(RING_GAP_PX), scaled_px(RING_WIDTH_PX), health,
                      health_color(colours, health), colours["track"])
        if heading is not None:
            draw_nose(painter, cx, cy, *nose, colours["nose"], turn)
    if selected:
        painter.setPen(_pen(colours["ink"], SELECT_WIDTH_PX))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), select_ring(r), select_ring(r))


def mark_edge(mark: str, r: float, selected: bool = False) -> float:
    """The outer radius of all that is round a unit's mark: a player's out to
    the arc of a damage shield, whether they have one or not."""
    if mark == MARK_PLAYER:
        ring, width = (select_ring(r), SELECT_WIDTH_PX) if selected else shield_ring(r)
        return ring + width / 2
    if mark == MARK_BOSS:
        past = scaled_px(SELECT_GAP_PX) + SELECT_WIDTH_PX / 2 if selected else scaled_px(4) + scaled_px(3) / 2
        return r * BOSS_SCALE + past
    return r + SELECT_WIDTH_PX / 2 if selected else r * ADD_SCALE * 1.5


def portal_reach(mark: str, r: float, selected: bool = False) -> float:
    """The outer radius of the pool under a unit in a portal (draw_pool): the
    rim clear of all that is round its mark, the selection ring too, which
    a boss's has room for always."""
    return mark_edge(mark, r, selected or mark == MARK_BOSS) + scaled_px(PORTAL_GAP_PX) + scaled_px(PORTAL_RIM_PX)


def draw_pool(painter: QPainter, colours: dict, cx: float, cy: float, reach: float) -> None:
    """The pool a unit in a portal stands in, *reach* (portal_reach) to its
    rim's outer edge: under the whole of its mark, which says all it says
    elsewhere."""
    rim = scaled_px(PORTAL_RIM_PX)
    painter.setPen(_pen(colours["portal"], rim))
    painter.setBrush(colours["pool"])
    painter.drawEllipse(QPointF(cx, cy), reach - rim / 2, reach - rim / 2)


def draw_body(painter: QPainter, colours: dict, cx: float, cy: float, r: float, role: str, number,
              look: str, font: QFont) -> None:
    """A player's body: the role shape with their number, and the marks of
    a gap in the log and of their death."""
    ink, muted, base = colours["ink"], colours["muted"], colours["base"]
    width = max(1.2, scaled_px(1.5))
    shape = role_path(cx, cy, r, role)
    painter.setFont(font)
    text = "" if number is None else str(number)
    # In a tank's shield a little up, where it is broad: at the middle its
    # foot took up to 3 px off the corners of two digits in a wide font
    # (DejaVu Sans, 130 and 180 to 200% text)
    line_y = cy - r / 8 if role == "T" else cy
    if look == ALIVE:
        # A clear pixel round it: with every ring under every body, two
        # bodies that touch ran into one. It ends at the player's own ring of
        # health, which the corners of a shield and of a cross come close to:
        # whole, it hid over a third of that ring's width for 30 of 360
        # degrees round a tank at 150% text and for 84 round a healer
        inside, edge = QPainterPath(), health_ring_edge(r)
        inside.addEllipse(QPointF(cx, cy), edge, edge)
        painter.save()
        painter.setClipPath(inside, Qt.IntersectClip)
        painter.strokePath(shape, _pen(base, 1 + 2 * scaled_px(1)))
        painter.restore()
        painter.setPen(_pen(ink, 1.0))
        painter.setBrush(ink)
        painter.drawPath(shape)
        _draw_number(painter, cx, line_y, r, text, base)
    elif look == DEAD:
        # The cross behind their shape, as it is behind the icon in a badge.
        # Over it, it filled the notches of a healer's cross, which was then
        # a crossed box, and the rim that kept it off the number ate parts of
        # the shield's and the cross's outlines
        draw_cross(painter, cx, cy, r * DEAD_CROSS, colours["damage"], max(1.4, r * 0.18))
        painter.setPen(_pen(muted, width))
        painter.setBrush(base)
        painter.drawPath(shape)
        _draw_number(painter, cx, line_y, r, text, ink)
    else:   # STALE, in ink; LOST, muted
        line = ink if look == STALE else muted
        if role in ("T", "H"):   # broken up, a shield or a cross of this size is neither
            painter.setPen(_pen(line, scaled_px(1)))
        else:
            painter.setPen(_pen(line, width, Qt.DashLine if look == STALE else Qt.DotLine))
        painter.setBrush(base)
        painter.drawPath(shape)
        _draw_number(painter, cx, line_y, r, text, line)


def draw_member(painter: QPainter, colours: dict, cx: float, cy: float, r: float, role: str,
                number, look: str, health: float | None, shield: float, font: QFont,
                crossed: bool = False) -> None:
    """A player in a badge (see the module), their role's icon about (*cx*,
    *cy*): the icon, the number under it, the bar of their health and the
    line of their damage shield. A role with no icon is a circle, as its mark
    is. *health* and *shield*: draw_rings's; *crossed*: another badge's line
    runs through this one, and the icon and the number stand clear of it."""
    ink, muted, base = colours["ink"], colours["muted"], colours["base"]
    dead = look == DEAD

    def icon(side: float) -> QPainterPath:
        return (role_icons.placed(role, cx - side / 2, cy - side / 2, side)
                or role_path(cx, cy, side * 0.4, role))
    if dead:
        # The cross under the icon, which is a little smaller: over it, one
        # of its strokes ran along the sword and hid it
        draw_cross(painter, cx, cy, r * 0.95, colours["damage"], max(1.4, r * 0.18))
    shape = icon(2 * r * 13 / 16 if dead else 2 * r)
    if dead or crossed:   # a wider rim round a dead one's left specks of the cross
        painter.strokePath(shape, _pen(base, 2 * scaled_px(1 if dead else NUMBER_RIM_PX)))
    if look in (ALIVE, DEAD):
        painter.fillPath(shape, muted if dead else ink)
    else:   # hollow, as a shield or a cross is on its own
        line = scaled_px(1)
        painter.setPen(_pen(ink if look == STALE else muted, line))
        painter.setBrush(base)
        painter.drawPath(icon(2 * r - line))
    bar = QRectF(cx - r, cy + r + scaled_px(PILE_BAR_PX), 2 * r, max(2, scaled_px(PILE_BAR_HEIGHT_PX)))
    # The digits midway between a shield's foot and the bar at every text
    # size: a line of text has its digits a little under its own middle, and
    # set by that middle they stood 1 px over the bar from 110 to 150% text
    # and 3 to 5 under the icon
    line = QFontMetricsF(font)
    low = (line.ascent() - line.descent() - line.capHeight()) / 2
    painter.setFont(font)
    _draw_number(painter, cx, (cy + r * 7 / 8 + bar.top()) / 2 - low, r, "" if number is None else str(number),
                 muted if look == LOST else ink, halo=base if crossed else None)
    painter.fillRect(bar, colours["track"])
    if look not in (ALIVE, STALE) or health is None:
        return
    share = max(0.0, min(1.0, health))
    if share > 0:
        painter.fillRect(QRectF(bar.left(), bar.top(), bar.width() * share, bar.height()),
                         health_color(colours, share))
    if shield > 0:
        painter.fillRect(QRectF(bar.left(), bar.bottom(), max(1.0, bar.width() * min(1.0, shield)),
                                scaled_px(PILE_SHIELD_PX)), colours["shield"])


def _frame(painter: QPainter, square: QRectF, width: int, color) -> None:
    """The edge of *square*, *width* wide, inside it."""
    within = square.adjusted(width, width, -width, -width)
    path = QPainterPath()
    path.addRect(square)
    path.addRect(within)
    painter.fillPath(path, color)


def draw_buff(painter: QPainter, colours: dict, box: QRectF, picture: QImage, mark: BuffMark,
              ratio: float) -> None:
    """The picked buff's icon in *box* (#678), its outline with it: *picture*,
    already of the size it has on a screen of this pixel *ratio*
    (buff_inner), on the canvas's colour, in the outline *mark* says. Every
    edge is put on a whole pixel of the screen, which a box at 100% text is
    not on at a ratio of 1.5. The double outline is half as wide again as
    the single one, over the picture's edge, so the square is the same."""
    def px(length):
        return max(1, round(scaled_px(length) * ratio))
    painter.save()
    painter.scale(1 / ratio, 1 / ratio)
    square = QRectF(round(box.left() * ratio), round(box.top() * ratio),
                    round(box.width() * ratio), round(box.height() * ratio))
    line = px(BUFF_LINE_PX)
    inner = square.adjusted(line, line, -line, -line)
    painter.fillRect(inner, colours["base"])
    painter.drawImage(inner.topLeft(), picture)
    if mark.outline is None:
        hair = px(1)
        _frame(painter, inner.adjusted(-hair, -hair, hair, hair), hair, colours["muted"])
    elif mark.double:
        wide = math.ceil(BUFF_DOUBLE * line)
        each = max(1, round(wide * (1 - DOUBLE_GAP) / 2))
        _frame(painter, square, wide, mark.outline)
        _frame(painter, square.adjusted(each, each, -each, -each), wide - 2 * each, colours["base"])
    else:
        _frame(painter, square, line, mark.outline)
    painter.restore()


def buff_inner(box: QRectF, ratio: float) -> int:
    """The side of the picture draw_buff has room for in *box*, in the
    screen's own pixels."""
    return round(box.width() * ratio) - 2 * max(1, round(scaled_px(BUFF_LINE_PX) * ratio))


def draw_boss(painter: QPainter, colours: dict, cx: float, cy: float, r: float, look: str,
              health: float | None, heading: float | None, selected: bool = False,
              turn=None) -> None:
    """A boss: a hexagon in the boss colour with its health ring and nose;
    hollow and crossed at health 0, outlined dashed or dotted after a gap.
    *turn*: draw_nose's."""
    br = r * BOSS_SCALE
    color, base = colours["boss"], colours["base"]
    width = max(1.2, scaled_px(1.5))
    if look in (ALIVE, STALE) and health is not None:
        draw_ring(painter, cx, cy, br + scaled_px(4), scaled_px(3), health,
                  health_color(colours, health), colours["track"])
    if look in (ALIVE, STALE) and heading is not None:
        draw_nose(painter, cx, cy, br + scaled_px(6), heading, scaled_px(8), scaled_px(4.5),
                  colours["nose"], turn)
    if selected:
        painter.setPen(_pen(colours["ink"], SELECT_WIDTH_PX))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(cx, cy), br + scaled_px(SELECT_GAP_PX), br + scaled_px(SELECT_GAP_PX))
    shape = hexagon_path(cx, cy, br)
    if look == ALIVE:
        painter.setPen(_pen(color, 1.0))
        painter.setBrush(color)
    elif look == DEAD:
        painter.setPen(_pen(colours["muted"], width))
        painter.setBrush(base)
    else:
        painter.setPen(_pen(color, width, Qt.DashLine if look == STALE else Qt.DotLine))
        painter.setBrush(base)
    painter.drawPath(shape)
    if look == DEAD:
        draw_cross(painter, cx, cy, br * 0.8, colours["damage"], max(1.4, r * 0.18))


def draw_add(painter: QPainter, colours: dict, cx: float, cy: float, r: float, look: str,
             heading: float | None, turn=None) -> None:
    """A hostile unit: a small triangle pointing where it faces, a cross
    at health 0, outlined dashed or dotted after a gap. *turn*: draw_nose's."""
    rr = r * ADD_SCALE
    color = colours["hostile"]
    if look == DEAD:
        draw_cross(painter, cx, cy, rr * 0.9, color, max(1.2, scaled_px(1.4)))
        return
    fx, fy = facing(heading or 0.0)
    if turn is not None:
        fx, fy = turn(fx, fy)
    px, py = -fy, fx
    triangle = QPolygonF([QPointF(cx + fx * rr * 1.5, cy + fy * rr * 1.5),
                          QPointF(cx - fx * rr + px * rr, cy - fy * rr + py * rr),
                          QPointF(cx - fx * rr - px * rr, cy - fy * rr - py * rr)])
    if look == ALIVE:
        painter.setPen(_pen(color, 1.0))
        painter.setBrush(color)
    else:
        painter.setPen(_pen(color, max(1.2, scaled_px(1.3)), Qt.DashLine if look == STALE else Qt.DotLine))
        painter.setBrush(colours["base"])
    painter.drawPolygon(triangle)


def draw_small(painter: QPainter, colours: dict, cx: float, cy: float, r: float, mark: str,
               font: QFont) -> None:
    """A pet (a small hollow dot), a companion (a 'C'), a player with no
    fight-table row (a small hollow circle in ink), or a unit neither
    hostile nor a player's, or never announced (a grey '+')."""
    width = max(1.2, scaled_px(1.4))
    painter.setBrush(Qt.NoBrush)
    if mark == MARK_PET:
        painter.setPen(_pen(colours["muted"], width))
        painter.drawEllipse(QPointF(cx, cy), r * SMALL_SCALE, r * SMALL_SCALE)
    elif mark == MARK_LOOSE:
        painter.setPen(_pen(colours["ink"], width))
        painter.drawEllipse(QPointF(cx, cy), r * LOOSE_SCALE, r * LOOSE_SCALE)
    elif mark == MARK_COMPANION:
        painter.setPen(_pen(colours["muted"], width))
        painter.drawEllipse(QPointF(cx, cy), r * 0.75, r * 0.75)
        painter.setFont(font)
        painter.setPen(colours["ink"])
        painter.drawText(QRectF(cx - r, cy - r, 2 * r, 2 * r), Qt.AlignCenter, "C")
    else:
        k = r * SMALL_SCALE * 1.1
        painter.setPen(_pen(colours["muted"], width))
        painter.drawLine(QPointF(cx - k, cy), QPointF(cx + k, cy))
        painter.drawLine(QPointF(cx, cy - k), QPointF(cx, cy + k))


def marker_icon(mark: str, role: str, side: int, dark: bool, dpr: float = 1.0,
                ink=None) -> QImage:
    """The table's picture of a unit: a tank's or a healer's role icon,
    and for the rest the canvas's own shape (a circle, a hexagon, a triangle,
    a small circle), filled with the ink (the boss's colour for a boss, the
    adds' for an add), *side* pixels square at device pixel ratio *dpr*;
    with *ink* (a colour name), every shape in it, as on a selected row,
    drawn in the table's highlighted text. An image, cached for the run as
    the glyphs are: a QPixmap kept in a module would outlive the
    application."""
    ink = QColor(ink).name() if ink is not None else None
    key = (mark, role, side, bool(dark), round(dpr, 2), ink)
    cached = _icons.get(key)
    if cached is not None:
        return cached
    device = max(1, round(side * dpr))
    image = QImage(device, device, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    image.setDevicePixelRatio(dpr)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    colours = colors(dark)
    if ink is not None:
        colours["ink"] = colours["boss"] = QColor(ink)
    c = side / 2
    if mark == MARK_BOSS:
        r = side * 0.46 / BOSS_SCALE
        painter.setPen(_pen(colours["boss"], 1.0))
        painter.setBrush(colours["boss"])
        painter.drawPath(hexagon_path(c, c, r * BOSS_SCALE))
    elif mark == MARK_PLAYER and role in ("T", "H"):
        # With no number to hold, the icon itself: the cross grown for one is
        # a block at this size
        painter.fillPath(role_icons.placed(role, 0, 0, side), colours["ink"])
    elif mark == MARK_PLAYER:
        r = side * 0.36
        painter.setPen(_pen(colours["ink"], 1.0))
        painter.setBrush(colours["ink"])
        painter.drawPath(role_path(c, c, r, role))
    elif mark == MARK_ADD:
        # The canvas's triangle, pointing up (#302: a picked add has a row)
        k = side * 0.3
        color = colours["hostile"] if ink is None else colours["ink"]
        painter.setPen(_pen(color, 1.0))
        painter.setBrush(color)
        painter.drawPolygon(QPolygonF([QPointF(c, c - k * 1.3), QPointF(c + k, c + k),
                                       QPointF(c - k, c + k)]))
    else:
        painter.setPen(_pen(colours["ink"], 1.2))
        painter.setBrush(Qt.NoBrush)
        painter.drawEllipse(QPointF(c, c), side * 0.25, side * 0.25)
    painter.end()
    _icons[key] = image
    return image


def role_icon(role: str, side: int, dark: bool, dpr: float = 1.0, ink=None) -> QImage | None:
    """The Role column's picture of a role (#446): its icon
    (gui.role_icons), *side* pixels square, in the ink or in *ink* (a colour
    name, a selected row's); None for a role that has none."""
    return role_icons.image(role, ink if ink is not None else colors(dark)["ink"], side, dpr)


_icons: dict = {}


# ------------------------------------------------------------- the canvas --

def _shares(state) -> tuple[float | None, float]:
    """(the health, the damage shield) of a unit as shares of its maximum
    health; (None, 0) where that is not known."""
    if state.health_max <= 0:
        return None, 0.0
    return state.health / state.health_max, state.shield / state.health_max


class Placed(NamedTuple):
    """A drawn unit on the canvas: the UnitAt, its centre, whether it was
    pinned to the edge (it stands outside the fitted box), and the radius
    a click finds it within."""
    unit: UnitAt
    point: QPointF
    pinned: bool
    hit: float


class Pile(NamedTuple):
    """Numbered players whose markers overlap by over a quarter (closer
    than PILE_SHARE radii), drawn as one badge that lists them, so no
    number hides another: *members* (Placed, in number order), the
    *centre* they stand round, the badge's *rect*, and for each member the
    middle of their icon in it (*cells*) and the box of all that is theirs,
    the icon, the number and the bars (*boxes*), which a click finds."""
    members: tuple
    centre: QPointF
    rect: QRectF
    cells: tuple
    boxes: tuple


# The order units are drawn in, last on top: the selected unit is drawn
# after all of them
_DRAW_ORDER = {MARK_UNKNOWN: 0, MARK_OTHER: 0, MARK_PET: 1, MARK_ADD: 2, MARK_COMPANION: 3,
               MARK_LOOSE: 4, MARK_BOSS: 5, MARK_PLAYER: 6}


class PositionsCanvas(QWidget):
    """The plain canvas of one moment (see the module): painted, never in
    the Tab chain; the table beside it carries the keyboard and the
    screen reader. A click on a marker asks for that unit (unit_clicked,
    its selection key). The wheel zooms at the pointer and a drag on the
    canvas pans (#241): the reader's view, kept until reset_view, a zoom
    and the shift of the box's centre in map units, applied in projection
    to the scene's box (in the isometric view, to the scene's bounds, the
    shift from their middle), so the marks, the piles, the labels, the hit
    test, the grid and the trails all follow it; view_changed tells the
    window."""

    unit_clicked = Signal(str)
    view_changed = Signal()
    resized = Signal()   # the canvas shows another part of the map at the same view

    def __init__(self, parent=None):
        super().__init__(parent)
        self._scene = None
        self._message = ""
        self._names = NO_MASK
        self._zoom = 1.0
        # The place in the middle of the view less the middle of what it is
        # fitted to (_fit_middle: the box's centre, or the bounds'), map units
        self._shift = (0.0, 0.0)
        self._press = None         # (where pressed, where last moved) on no mark: a drag may follow
        self._icon_pressed = None  # the key of the unit whose icon was pressed, selected if none does
        self._dragged = False
        self._trails = None        # positions_trails.TrailSet
        self._trail = (trails.TRAIL_OFF, trails.WHOSE_SELECTED, 0)  # (length, whose, fight start)
        self._keys: dict = {}      # unit key -> track, for the trails' TrailSet
        self._strokes = (None, [])  # (what they were worked out for, trail_strokes)
        self._followed: dict = {}  # unit key -> positions_ticks.Follow: the ticked units (#302)
        self._shade = None
        self._walls = None         # positions_walls.Walls of the moment's map (#418)
        self._markers = None       # positions_markers.Shown of the moment's map (#532)
        self._buff = None          # (the picked buff's icon, selection key -> BuffMark), #678
        self._buff_pictures: dict = {}   # side in the screen's pixels -> that icon so large
        self._buff_spots: dict = {}      # selection key -> its square, of the last layout()'s players on their own
        self._buff_sides: dict = {}      # and its side of the mark (0 above, below, right, left), with since when
        self._moving = False       # whether the players' icons move: while the fight plays
        self._pace = 1             # and how many times as fast as the fight
        self._icon_size = ICON_SIZES[0]   # the players' icons', one of ICON_SIZES
        self._isometric = False    # Show's Isometric view (positions_tilt): the ground tilted
        # The last switch of the view, where it changed the shift
        # (set_isometric): (the shift it left, what the scene was fitted to,
        # the shift before it). None where it left the shift as it was
        self._switched = None
        # The shift the last switch gave a view that stood on its fit's
        # middle, zoomed: the way to the place it had in the middle, and no
        # move of the reader's (set_isometric, zoom_by). None seen from above
        # by a reader who never switched
        self._carried = None
        self._overlay = None       # the view's buttons, in the bottom right corner
        self._stack = None         # the positions_stacks.Stack whose icons are up in _stack_tip
        self._stack_tip = None     # positions_stacks.StackTip, once a stack was pointed at
        self._stack_ground = None  # where the pointer may go and leave it up
        self._other_badges = ()    # the badges of the picture's other stacks then
        self._elsewhere = QTimer(self)    # it rests there on what is not of the stack
        self._elsewhere.setSingleShot(True)
        self._elsewhere.timeout.connect(self._rest_elsewhere)
        self._elsewhere_at = QPointF()
        self.setFocusPolicy(Qt.NoFocus)
        # Every paint fills the whole canvas first, so the window, the
        # splitter and the pane under it are not painted again with it at
        # each frame of playback (see the module)
        self.setAttribute(Qt.WA_OpaquePaintEvent)
        self.setMinimumSize(*CANVAS_LEAST)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setAccessibleName("Positions")

    # ---- what it shows ----

    def set_scene(self, scene: Scene | None, names=None) -> None:
        self._scene = scene
        self._message = ""
        if names is not None:
            self._names = names
        self.update()

    def set_moving(self, on: bool, speed: int = 1) -> None:
        """Whether the players' icons move: while the fight plays, whose
        frames paint them (see the module). *speed*: how many times as
        fast as the fight it plays, for the time a buff's icon keeps its
        side (_place_buffs), which is the reader's and not the fight's."""
        self._moving = bool(on)
        self._pace = max(1, int(speed))

    def set_icon_size(self, size: int) -> None:
        """The players' icons' size on the picture, one of ICON_SIZES."""
        if size != self._icon_size:
            self._icon_size = size
            self.update()

    def set_isometric(self, on: bool) -> None:
        """Show's Isometric view (positions_tilt): the ground tilted and
        everything on it upright, or seen from above. The zoom is kept. The
        two views are fitted round different middles (the box's, and the
        bounds' along the tilted screen's axes), and the shift is the way
        from the fit's own middle, so what becomes of it is one of three
        things (positions_tilt has what each is for, and the measures).

        The fitted view becomes the other view's fitted one: a view on its
        fit's middle at a zoom of 1. On the middle is a shift under
        SHIFT_NONE, which the other view has as none at all: a wheel in and
        out at the pointer leaves a remainder of about 1e-17, not a move of
        the reader's.

        Where the fit is the moment's own (Scene.moving: the view follows
        the group) the shift is left as it stands. It is the way from the
        group's middle, which both fits have, and the way between the two
        middles is another at every moment: carried over once, it stayed
        in the shift, and the group left the picture as the fight played.

        Otherwise the shift changes by what lies between the two middles,
        so the place in the middle of the canvas stays there: for a view
        the reader moved, and for one only zoomed, with the buttons, which
        stood on its fit's middle. The shift such a view is given is the
        switch's and no move of the reader's (*_carried*): zoomed back to 1
        with that shift it is the fitted view (zoom_by), and a view that
        the sum brings within SHIFT_NONE of the other fit's middle is on
        it, with no shift at all.

        Switched back with the view as the switch left it and the same fit,
        the shift is the very one it was, not a sum undone, which is a last
        digit off: the view from above is then the picture it was, to the
        pixel. Nothing is told: the caller marks the small map anew."""
        if bool(on) == self._isometric:
            return
        scene = self._scene
        fitted_to = None if scene is None else (scene.box, scene.bounds)
        before = self._fit_middle()
        self._isometric = bool(on)
        after = self._fit_middle()
        back, self._switched = self._switched, None
        was = self._shift
        if before is not None and not scene.moving:
            unmoved = math.hypot(*was) < SHIFT_NONE
            if back is not None and back[:2] == (was, fitted_to):
                self._shift = back[2]
            elif unmoved and self._zoom == 1.0:
                self._shift = (0.0, 0.0)
            else:
                self._shift = (was[0] + before[0] - after[0], was[1] + before[1] - after[1])
                if math.hypot(*self._shift) < SHIFT_NONE:
                    self._shift = (0.0, 0.0)
            if self._shift != was:
                self._switched = (self._shift, fitted_to, was)
            self._carried = self._shift if unmoved and math.hypot(*self._shift) >= SHIFT_NONE else None
        self.update()

    def isometric(self) -> bool:
        return self._isometric

    def set_message(self, text: str) -> None:
        """Words in place of the moment ('Reading the fight's lines…')."""
        self._scene = None
        self._message = text
        self.update()

    def set_trails(self, trail_set, length: int, whose: str, fight_start: int) -> None:
        """The trails to draw (positions_trails): *trail_set* of the fight
        read (None for none), *length* one of TRAIL_LENGTHS, *whose*
        one of its WHOSE_ values, *fight_start* where a whole-fight
        trail starts (ms since BEGIN_LOG). Drawn at the next paint."""
        if trail_set is not self._trails:
            self._keys = ({} if trail_set is None else
                          {unit_key_of(track): track for track in trail_set.states.tracks})
        self._trails = trail_set
        self._trail = (length, whose, fight_start)
        self.update()

    def set_followed(self, followed: dict) -> None:
        """The ticked units (#302): selection key -> how each is drawn (a
        colour and whether its trail is the double stroke, as
        positions_ticks.Follow). Each has its trail, where Show draws its
        side's (trail_units), its name beside its
        mark and a mark of its own (see the module)."""
        followed = dict(followed or {})
        if followed != self._followed:
            self._followed = followed
            self.update()

    def set_shade(self, shade) -> None:
        """The grey map (positions_shade.Shade) or the boss's room
        (positions_room.Room) drawn under everything, None for the bare
        surface. The same rooms come as another object at every moment, and
        an update would close a stack's window (update)."""
        if shade != self._shade:
            self._shade = shade
            self.update()

    def shade(self):
        return self._shade

    def set_walls(self, walls) -> None:
        """The walls drawn under the marks (positions_walls.Walls), None for
        the grid alone."""
        if walls is not self._walls:
            self._walls = walls
            self.update()

    def walls(self):
        return self._walls

    def set_markers(self, shown) -> None:
        """The raid addons' markers drawn under the units, over the walls
        (positions_markers.Shown, what a Layer has on the moment's map);
        None, or one that holds nothing, for none, and then the canvas
        paints what it painted before there were any."""
        shown = shown if shown else None
        if shown is not self._markers:
            self._markers = shown
            self.update()

    def markers(self):
        return self._markers

    def set_buff(self, image: QImage | None, marks: dict | None = None) -> None:
        """The picked buff (#678): its icon, and how it stands on each unit
        that has it at the moment (selection key -> BuffMark). None for no
        buff picked, and then the canvas paints what it painted before
        there was one; a buff nobody has is still picked."""
        buff = None if image is None else (image, dict(marks or {}))
        if buff != self._buff:
            if buff is None or self._buff is None or buff[0] != self._buff[0]:
                self._buff_pictures = {}
                self._buff_sides = {}
            self._buff = buff
            self.update()

    def buff(self):
        return self._buff

    def followed(self) -> dict:
        return dict(self._followed)

    def set_overlay(self, widget) -> None:
        """*widget* (the window's zoom and Fit buttons) in the canvas's
        bottom right corner, kept there, clear of the notes along the top;
        the badges and labels keep off it."""
        widget.setParent(self)
        self._overlay = widget
        self._place_overlay()
        widget.installEventFilter(self)
        widget.show()

    def eventFilter(self, watched, event) -> bool:
        """The pointer is on the buttons: off a stack whose icons are up
        (#555). They lie in the canvas, which is sent no Leave for it, and
        no move of the pointer on them."""
        if event.type() == QEvent.Enter:
            self.close_stack()
        return super().eventFilter(watched, event)

    def overlay_rect(self) -> QRectF | None:
        overlay = self._overlay
        if overlay is None or not overlay.isVisible():
            return None
        return QRectF(overlay.geometry())

    def _place_overlay(self) -> None:
        overlay = self._overlay
        if overlay is None:
            return
        overlay.adjustSize()
        gap = scaled_px(4)
        overlay.move(max(0, self.width() - overlay.width() - gap),
                     max(0, self.height() - overlay.height() - gap))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self._place_overlay()
        self.resized.emit()

    # ---- the reader's view (#241) ----

    def zoom(self) -> float:
        return self._zoom

    def shift(self) -> tuple:
        return self._shift

    def view_is_fitted(self) -> bool:
        """Whether the view is the fitted box as it is (no zoom, no pan)."""
        return self._zoom == 1.0 and self._shift == (0.0, 0.0)

    def reset_view(self) -> None:
        """Back to the fitted box (Fit, a new fight, a new map frame)."""
        changed = not self.view_is_fitted()
        self._zoom, self._shift = 1.0, (0.0, 0.0)
        self._carried = None
        self._press = None
        self._buff_sides = {}   # another fight's units have the same keys
        if self._dragged:  # a reset in the middle of a drag ends it
            self._dragged = False
            self.unsetCursor()
        if changed:
            self.update()
            self.view_changed.emit()

    def zoom_by(self, factor: float, anchor: QPointF | None = None) -> None:
        """Zoom by *factor* (over 1 in), the map point under *anchor* (the
        canvas's centre when None) kept where it is, within ZOOM_MIN and
        ZOOM_MAX. One thing more after a switch of the view (set_isometric)
        gave a zoomed view that stood on its fit's middle a shift, to keep
        its place: zoomed back to 1 with that shift, which the reader did
        not make, it is the fitted view, with none."""
        view = self.projection()
        zoom = max(ZOOM_MIN, min(ZOOM_MAX, self._zoom * factor))
        if abs(zoom - 1.0) < 1e-6:
            zoom = 1.0  # a fine-step wheel's way back lands on the fitted scale exactly
        if view is None or zoom == self._zoom:
            return
        anchor = QPointF(self.width() / 2, self.height() / 2) if anchor is None else QPointF(anchor)
        mx, my = view.map_of(anchor.x(), anchor.y())
        self._zoom = zoom
        view = self.projection()
        # Shift the view's centre so the map point is under the anchor again
        x, y = view.point(mx, my)
        dx, dy = view.offset(x - anchor.x(), y - anchor.y())
        sx, sy = self._shift
        self._shift = (sx + dx, sy + dy)
        kept = self._carried
        if kept is not None and zoom == 1.0 and math.hypot(self._shift[0] - kept[0],
                                                          self._shift[1] - kept[1]) < SHIFT_NONE:
            self._shift, self._carried = (0.0, 0.0), None
        self.update()
        self.view_changed.emit()

    def pan_by(self, dx: float, dy: float) -> None:
        """Move the picture by *dx*, *dy* pixels (the view the other way)."""
        view = self.projection()
        if view is None or (dx == 0 and dy == 0):
            return
        dx, dy = view.offset(dx, dy)
        sx, sy = self._shift
        self._shift = (sx - dx, sy - dy)
        self.update()
        self.view_changed.emit()

    def view_box(self):
        """The box the view from above fits to the widget, the reader's
        view applied to the scene's box; None without one. (The isometric
        view fits the scene's bounds with the same zoom and shift:
        projection.)"""
        scene = self._scene
        if scene is None or scene.box is None:
            return None
        x0, x1, y0, y1 = scene.box
        cx, cy = (x0 + x1) / 2 + self._shift[0], (y0 + y1) / 2 + self._shift[1]
        half_w, half_h = (x1 - x0) / 2 / self._zoom, (y1 - y0) / 2 / self._zoom
        return (cx - half_w, cx + half_w, cy - half_h, cy + half_h)

    def view_bounds(self):
        """What the isometric view is fitted to (left, right, top, bottom
        along the tilted screen's axes at a scale of 1): the scene's bounds,
        or its box's four corners for a scene that has none; None without a
        box."""
        scene = self._scene
        if scene is None or scene.box is None:
            return None
        return scene.bounds if scene.bounds is not None else tilt.corner_bounds(scene.box)

    def _fit_middle(self):
        """The place of the map the fitted view has in the middle of the
        canvas, to which the reader's shift is added: the middle of the
        scene's box seen from above, of its bounds in the isometric view;
        None without a box."""
        scene = self._scene
        if scene is None or scene.box is None:
            return None
        if self._isometric:
            return tilt.middle_of(self.view_bounds())
        x0, x1, y0, y1 = scene.box
        return (x0 + x1) / 2, (y0 + y1) / 2

    def visible_box(self):
        """The part of the map the whole canvas shows, its margins with it
        (x0, x1, y0, y1); None without a box. In the isometric view, the
        bounds of the slanted area it shows (visible_quad), which hold
        places the canvas does not show."""
        view = self.projection()
        return None if view is None else view.map_bounds(self.width(), self.height())

    def visible_quad(self):
        """The four corners of the part of the map the whole canvas shows:
        the canvas's top left, top right, bottom right and bottom left, each
        (x, y) on the map; None without a box. Seen from above they are
        visible_box's corners; in the isometric view a slanted rectangle,
        which the small map marks (positions_map)."""
        view = self.projection()
        return None if view is None else view.quad(self.width(), self.height())

    def scene(self) -> Scene | None:
        return self._scene

    def message(self) -> str:
        return self._message

    # ---- the colours, read from the palette at paint ----

    def dark(self) -> bool:
        return is_dark(self)

    def colours(self) -> dict:
        return colors(self.dark(), self.palette().color(QPalette.Base))

    def ink(self) -> QColor:
        return self.colours()["ink"]

    def muted(self) -> QColor:
        return self.colours()["muted"]

    def hostile_color(self) -> QColor:
        return self.colours()["hostile"]

    def boss_color(self) -> QColor:
        return self.colours()["boss"]

    # ---- geometry ----

    def radius(self) -> float:
        return float(scaled_px(RADIUS_PX))

    def margin(self) -> float:
        """Room kept round the fitted box for a player's marker with all that
        is round it: out to the outer edge of the selection ring."""
        return math.ceil(select_ring(self.radius()) + SELECT_WIDTH_PX / 2)

    def transform(self):
        """(scale, x origin, y origin) taking the view's box (view_box) to
        the widget, None when there is no box. Seen from above, a place
        (x, y) is drawn at origin + scale x (x, y). In the isometric view
        these are the projection's own three, the ground's scale and where
        the map's (0, 0) is drawn, and a place goes through projection."""
        view = self.projection()
        return None if view is None else (view.scale, view.ox, view.oy)

    def projection(self):
        """The positions_tilt.Projection of the view, flat or tilted
        (set_isometric): the one place the map becomes pixels. Seen from
        above it takes the view's box (view_box) to the widget; in the
        isometric view, the scene's bounds along the tilted screen's axes
        (view_bounds) with the reader's zoom and shift. None when there is
        no box."""
        box = self.view_box()
        if box is None:
            return None
        if self._isometric:
            return tilt.fit_bounds(self.view_bounds(), self.width(), self.height(), self.margin(),
                                   self._zoom, self._shift)
        return tilt.fit(box, self.width(), self.height(), self.margin())

    def _turn(self):
        """What turns a unit's facing into its direction on the canvas (the
        draw functions' *turn*): None seen from above."""
        return tilt.turned if self._isometric else None

    def placed(self) -> list[Placed]:
        """The drawn units with their centres, in drawing order (the
        selected last; in the isometric view, far to near within a kind's
        own order, which is from the top of the canvas down)."""
        scene, view = self._scene, self.projection()
        if scene is None or view is None:
            return []
        margin = self.margin()
        inner = QRectF(margin, margin, max(1.0, self.width() - 2 * margin),
                       max(1.0, self.height() - 2 * margin))
        r = self.radius()
        hits = {MARK_PLAYER: r * 1.35, MARK_BOSS: r * BOSS_SCALE + 2, MARK_ADD: max(6.0, r * 0.8),
                MARK_LOOSE: max(6.0, r * 0.8)}
        out = []
        # A unit under the view's buttons, out of the view or in it, is
        # pinned just above them, its arrow to where it stands: covered, it
        # could be neither seen nor clicked
        overlay = self.overlay_rect()
        under = overlay.adjusted(-r, -r, r, r) if overlay is not None else None
        for unit in scene.units:
            if unit.where != DRAWN:
                continue
            x, y = view.point(unit.state.x, unit.state.y)
            pinned = not inner.contains(QPointF(x, y))
            if pinned:
                x = min(max(x, inner.left()), inner.right())
                y = min(max(y, inner.top()), inner.bottom())
            if under is not None and under.contains(QPointF(x, y)):
                y = under.top() - scaled_px(2)
                pinned = True
            out.append(Placed(unit, QPointF(x, y), pinned, hits.get(unit.mark, max(6.0, r * 0.6))))
        # In the isometric view the marks the canvas's rules (_rank) leave
        # equal are drawn far to near, and a click finds the nearest first
        # (positions_tilt)
        rank, tilted = self._rank, self._isometric
        out.sort(key=lambda p: (rank(p.unit), p.point.y() if tilted else 0.0))
        return out

    def _rank(self, unit: UnitAt) -> tuple:
        """Where the canvas's rules put a unit in the drawing order, the
        later the higher. The selected unit on top of all. A ticked one
        (#302) on top of its own kind only: above every kind, a ticked
        boss's hexagon covered the players who stand on it and took their
        clicks. Then the living players over the dead."""
        return (unit.key == self._scene.selected, _DRAW_ORDER.get(unit.mark, 0),
                unit.key in self._followed, unit.mark == MARK_PLAYER and unit.look != DEAD)

    def _named(self, items: list) -> list:
        """*items* (Placed) in the order their names take their places in:
        the flat view's drawing order, by the canvas's rules (_rank) and
        then as the moment lists them. A name takes the first free side of
        its mark, so the order decides the side. In the isometric view the
        drawing order is far to near, and by it the names of two bosses
        side by side changed sides each time one passed the other in depth:
        at a step of 2 px one name went from 280 to 220 px down the canvas
        and the other's from 219 to 281."""
        if not self._isometric or not items:
            return items
        listed = {unit.key: k for k, unit in enumerate(self._scene.units)}
        return sorted(items, key=lambda item: (self._rank(item.unit), listed.get(item.unit.key, 0)))

    def layout(self) -> tuple[list, list]:
        """(the units drawn on their own, the piles): numbered players
        other than the selected one and the ticked ones, not pinned,
        closer than PILE_SHARE radii to another, gathered (with the
        players near those) into a badge at their mean place, kept inside
        the canvas and off the marks, the notes and the badges before it
        (_avoid). In the isometric view the badge is first hung under its
        own players' icons (_under) and then keeps off every player's icon
        as well, where that is at most BADGE_REACH_PX further than the
        marks alone send it: the icons stay where they are (icon_boxes),
        and a badge at its players' place lay on them (positions_tilt has
        the measures, and what a badge with no reach did). Seen from above
        a badge is placed as it always was, but on whole pixels (_put).
        While a buff is picked (#678) BUFF_PILE_SHARE is in PILE_SHARE's
        place, each place of a badge is higher by the icon's, and the icons
        of the players on their own have their places first (_place_buffs),
        which the badges keep off."""
        self._buff_spots = {}
        placed = self.placed()
        if not placed:
            return [], []
        r = self.radius()
        selected = self._scene.selected
        pileable = [item for item in placed if item.unit.mark == MARK_PLAYER and not item.pinned
                    and item.unit.key != selected and item.unit.key not in self._followed]
        parent = list(range(len(pileable)))
        share = PILE_SHARE if self._buff is None else BUFF_PILE_SHARE

        def near(a, b):
            return math.hypot(a.point.x() - b.point.x(), a.point.y() - b.point.y()) < share * r

        def root(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for i, a in enumerate(pileable):
            for j in range(i + 1, len(pileable)):
                b = pileable[j]
                if a.unit.inside == b.unit.inside and near(a, b):
                    parent[root(i)] = root(j)
        groups: dict = {}
        for i, item in enumerate(pileable):
            groups.setdefault(root(i), []).append(item)
        # A player in a portal shares no badge with one outside: where the mark
        # of one would lie on the other's, the one inside has a badge alone
        outside = [group[0] for group in groups.values() if len(group) == 1 and not group[0].unit.inside]
        groups = [sorted(group, key=lambda m: m.unit.number) for group in groups.values()
                  if len(group) > 1 or (group[0].unit.inside and any(near(group[0], one) for one in outside))]
        piled = {item.unit.key for group in groups for item in group}
        singles = [item for item in placed if item.unit.key not in piled]
        # A badge keeps off the players and bosses drawn on their own, and
        # off the badges before it, where the canvas has room
        piles = []
        if self._buff is not None:
            self._buff_spots = self._place_buffs(singles, r)
        taken = [self._extent(item, r) for item in singles if item.unit.mark in (MARK_PLAYER, MARK_BOSS)]
        taken += [box for box, _offset, _text in self.note_lines()]
        taken += self.trail_head_boxes() + self._overlay_taken()
        # In the isometric view every numbered player's icon stands over
        # their own place, a piled player's too, and no icon moves: the
        # badge does (_under, _avoid's *soft*)
        icons = self._icon_squares(placed) if groups and self._isometric else {}
        pad, gap = scaled_px(4), scaled_px(PILE_GAP_PX)
        over = 2 * r + scaled_px(BUFF_ROW_PX) if self._buff is not None else 0
        cell_w, cell_h = 2 * r + gap, over + 2 * r + 2 * scaled_px(PILE_UNDER_PX)
        for members in sorted(groups, key=lambda group: group[0].unit.number):
            cx = sum(m.point.x() for m in members) / len(members)
            cy = sum(m.point.y() for m in members) / len(members)
            per_row = min(len(members), PILE_PER_ROW)
            rows = math.ceil(len(members) / per_row)
            width, height = per_row * cell_w + 2 * pad, rows * cell_h + 2 * pad
            rect = QRectF(cx - width / 2, cy - height / 2, width, height)
            if icons:
                rect = self._avoid(self._under(rect, members, icons), taken, list(icons.values()))
            else:
                rect = self._avoid(rect, taken)
            taken.append(rect)
            boxes = tuple(QRectF(rect.left() + pad + (k % per_row) * cell_w,
                                 rect.top() + pad + (k // per_row) * cell_h, cell_w, cell_h)
                          for k in range(len(members)))
            cells = tuple(QPointF(box.left() + gap // 2 + r, box.top() + 1 + over + r) for box in boxes)
            piles.append(Pile(tuple(members), QPointF(cx, cy), rect, cells, boxes))
        return singles, piles

    def _put(self, rect: QRectF) -> QRectF:
        """*rect*, a badge's, kept inside the canvas and moved to the nearest
        whole pixel of the screen. Text is drawn on whole pixels whatever
        place it is given; icons and bars are not. Left at the part of a
        pixel its players' middle has, a moving badge's numbers stood 6.6 to
        7.5 px over the middle of their bars, by turns, and at 7 parts of 11
        tried the straight edges of a healer's cross were smeared over two
        rows of pixels (100% text, a pixel ratio of 1)."""
        rect, ratio = QRectF(rect), self.devicePixelRatioF()
        self._keep_inside(rect)
        rect.moveTo(round(rect.left() * ratio) / ratio, round(rect.top() * ratio) / ratio)
        return rect

    def _keep_inside(self, rect: QRectF) -> None:
        rect.moveLeft(min(max(rect.left(), 2), max(2, self.width() - rect.width() - 2)))
        rect.moveTop(min(max(rect.top(), 2), max(2, self.height() - rect.height() - 2)))

    def _under(self, rect: QRectF, members, icons: dict) -> QRectF:
        """A pile's badge *rect*, at its players' mean place, hung under
        their icons (the isometric view): moved straight down until its top
        is a pixel under the foot of the lowest of the *members*' icons
        (*icons*: _icon_squares), where it is not already. An icon stands
        over its player's place, its foot ICON_GAP_PX past the body, and a
        badge of one row reaches a pixel further up than that even when its
        players stand on one spot, a badge of two rows far further: at its
        own place it lay on the icons of the very players it lists. The
        players' place is still inside a badge hung this far, which then
        has no line to it, unless one of them stands more than a body's
        radius and ICON_GAP_PX less a pixel lower on the screen than their
        mean place. An icon the top of the canvas has put under its mark is
        not hung under. positions_tilt has what it gains and costs."""
        feet = [icons[m.unit.key].bottom() for m in members
                if m.unit.key in icons and icons[m.unit.key].bottom() <= m.point.y()]
        rect = QRectF(rect)
        if feet:
            rect.moveTop(max(rect.top(), max(feet) + 1))
        return rect

    def _avoid(self, rect: QRectF, taken: list, soft=()) -> QRectF:
        """*rect* inside the canvas, moved to the nearest of a few spots
        (beside each box it covers) where it covers nothing in *taken*;
        where none is free, the spot covering least. *soft*: boxes it keeps
        off where it can, never at the price of one in *taken*, and never
        far (the players' icons, for a badge in the isometric view). The
        spot it would take with no *soft* is worked out first, as it always
        was. Then, among that spot, the spots beside each *soft* box it
        covers and the others, those that lie at most BADGE_REACH_PX
        further from where it started: the one that covers least of *taken*
        (never more than the first spot, which is one of them), and of
        those the one with the least way to go and the least of *soft*
        under it, the whole of one *soft* box weighed as BADGE_ICON_WAY_PX
        of way and a part of one by its share. So a badge steps off an icon
        beside it, stays on the corner of one, and does not cross the group
        to clear an icon (positions_tilt has the measures of both numbers).
        Every spot is put on whole pixels (_put) before it is weighed, so
        that what is weighed is what is painted: put there afterwards, a
        badge that had just cleared a mark could end half a pixel on it.
        What a spot covers and its way are worked out once and kept for the
        second choice, and two boxes are intersected once, not twice
        (positions_tilt has what that saved)."""
        rect = self._put(rect)

        def covered(box, others=taken):
            return sum(part.width() * part.height()
                       for part in (box.intersected(other) for other in others if box.intersects(other)))
        first = covered(rect)
        if not first and not covered(rect, soft):
            return rect
        gap = scaled_px(3)

        def beside(others) -> list:
            out = []
            for other in others:
                if not rect.intersects(other):
                    continue
                for dx, dy in ((0, other.bottom() + gap - rect.top()), (0, other.top() - gap - rect.bottom()),
                               (other.right() + gap - rect.left(), 0), (other.left() - gap - rect.right(), 0)):
                    out.append(self._put(rect.translated(dx, dy)))
            return out
        centre = rect.center()

        def weighed(boxes) -> list:
            # (what it covers of *taken*, its way from where the badge started, the box)
            return [(covered(box), math.hypot(box.center().x() - centre.x(), box.center().y() - centre.y()), box)
                    for box in boxes]
        spots = [(first, 0.0, rect)] + weighed(beside(taken))
        near = min(spots, key=lambda spot: spot[:2])
        if not soft:
            return near[2]
        reach = near[1] + scaled_px(BADGE_REACH_PX)
        whole = scaled_px(BADGE_ICON_WAY_PX)

        def shares(box):
            return sum(part.width() * part.height() / (other.width() * other.height())
                       for part, other in ((box.intersected(other), other) for other in soft
                                           if box.intersects(other)))
        return min((spot for spot in spots + weighed(beside(soft)) if spot[1] <= reach),
                   key=lambda spot: (spot[0], spot[1] + whole * shares(spot[2])))[2]

    def piles(self) -> list:
        return self.layout()[1]

    # ---- trails (#246) ----

    def trail_units(self) -> list:
        """The drawn units with a trail at the moment, in drawing order:
        every numbered player under Every player, then the ticked units
        (#302), then the selected one, on top; with one side alone (#465)
        every numbered player or every enemy, and of the ticked and the
        selected only those of that side; [] with trails off or none
        set."""
        scene = self._scene
        length, whose, _start = self._trail
        if scene is None or self._trails is None or length == trails.TRAIL_OFF:
            return []
        side = {trails.WHOSE_FRIENDLY: FRIENDLY_MARKS, trails.WHOSE_ENEMIES: ENEMY_MARKS}.get(whose)
        every = {trails.WHOSE_EVERY: (MARK_PLAYER,), trails.WHOSE_FRIENDLY: (MARK_PLAYER,),
                 trails.WHOSE_ENEMIES: ENEMY_MARKS}.get(whose, ())
        out, ticked, chosen = [], [], None
        for unit in scene.units:
            if unit.where != DRAWN or unit.state is None or (side is not None and unit.mark not in side):
                continue
            if unit.key == scene.selected:
                chosen = unit
            elif unit.key in self._followed:
                ticked.append(unit)
            elif unit.mark in every:
                out.append(unit)
        return out + ticked + ([chosen] if chosen is not None else [])

    def trail_widest(self, unit) -> float:
        """The width of *unit*'s trail at its mark, at 100% text: thin for
        one of many (Every player's, an enemy side's adds)."""
        alone = (unit.mark == MARK_BOSS or unit.key in self._followed
                 or (self._scene is not None and unit.key == self._scene.selected))
        return TRAIL_WIDEST_PX if alone else TRAIL_EVERY_WIDEST_PX

    def trail_strokes(self) -> list:
        """(unit, positions_trails.Stroke) for each of trail_units with a
        track, in map coordinates, ending at the unit's place at the
        moment (glided while playing), chunks outside the view skipped."""
        scene, at = self._scene, self.transform()
        units = self.trail_units()
        if at is None or not units:
            return []
        # Worked out once a moment and view: the layout, the labels and the
        # paint all ask. The two views show other parts of the map at the
        # same three numbers
        key = (id(scene), scene, at, self.width(), self.height(), self._trail, id(self._trails),
               tuple(self._followed), self._isometric)
        if self._strokes[0] == key:
            return self._strokes[1]
        scale, ox, oy = at
        length, _whose, fight_start = self._trail
        t0, taper = trails.span_of(length, scene.t, fight_start)
        if self._isometric:
            # The bounds of the slanted area in view: a chunk more or less
            x0, x1, y0, y1 = self.visible_box()
            view = QRectF(x0, y0, x1 - x0, y1 - y0)
        else:
            view = QRectF(-ox / scale, -oy / scale, self.width() / scale, self.height() / scale)
        out = []
        for unit in units:
            track = self._keys.get(unit.key)
            if track is None:
                continue
            trail = self._trails.trail(track)
            out.append((unit, trails.stroke(trail, t0, scene.t, taper, scene.frame,
                                            (unit.state.x, unit.state.y), view)))
        self._strokes = (key, out)
        return out

    def trail_head_boxes(self) -> list:
        """Boxes round the selected unit's trail's newest TRAIL_HEAD_RADII
        radii of length, in pixels, which the badges and labels keep off
        where the canvas has room."""
        scene, view = self._scene, self.projection()
        if scene is None or view is None or scene.selected is None:
            return []
        strokes = [s for unit, s in self.trail_strokes() if unit.key == scene.selected]
        if not strokes:
            return []
        r = self.radius()
        newest = trails.TAPER_BANDS - 1
        pad = TRAIL_WIDEST_PX * text_scale() + 2
        boxes = []
        for (_style, band), path in strokes[0].paths.items():
            if band != newest:
                continue
            for k in range(path.elementCount()):
                element = path.elementAt(k)
                x, y = view.point(element.x, element.y)
                boxes.append(QRectF(x - pad, y - pad, 2 * pad, 2 * pad))
        # Only the stretch nearest the mark
        unit = next((u for u in scene.units if u.key == scene.selected), None)
        if unit is None or unit.state is None:
            return boxes
        hx, hy = view.point(unit.state.x, unit.state.y)
        reach = TRAIL_HEAD_RADII * r
        return [box for box in boxes
                if math.hypot(box.center().x() - hx, box.center().y() - hy) <= reach]

    def _paint_trails(self, painter, colours) -> None:
        """The trails (positions_trails): opaque, tapered, clipped to where
        the marks may stand, Every player's and the enemies' in the muted
        ink, a ticked unit's in its colour (#302), the selected unit's in ink unless it
        is ticked, on top. A double stroke is the trail drawn again down
        its middle in the canvas's colour, where it is a solid line; a
        gap's dashes and its oldest, thinnest band stay one line (see
        DOUBLE_LEAST_PX). On a grey map a ticked unit's trail lies on an
        edge of the bare surface (EDGE_PX), the ground its colours were
        chosen for. They lie on the ground: in the isometric view they are
        drawn through its tilt, as wide as seen from above (the pens are
        cosmetic), and before the players' icons, which stand on that
        ground; seen from above after them, as they always were
        (paintEvent)."""
        strokes = self.trail_strokes()
        if not strokes:
            return
        view = self.projection()
        margin = self.margin()
        selected = self._scene.selected
        k = text_scale()
        # A cosmetic pen is as wide as it says in the screen's own pixels
        sharp = self.devicePixelRatioF()
        painter.save()
        painter.setClipRect(QRectF(margin, margin, max(1.0, self.width() - 2 * margin),
                                   max(1.0, self.height() - 2 * margin)))
        painter.setTransform(QTransform(*view.matrix()), True)
        painter.setBrush(Qt.NoBrush)

        def pen_of(colour, width, style=None, edge=0.0):
            pen = QPen(colour, (width + edge) * sharp)
            pen.setCosmetic(True)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            if style in TRAIL_DASHES:   # as long under an edge as without it
                pen.setDashPattern([part * width / (width + edge) for part in TRAIL_DASHES[style]])
            elif edge:
                pen.setCapStyle(Qt.FlatCap)
                pen.setJoinStyle(Qt.BevelJoin)
            return pen
        for unit, stroke in strokes:
            mine = unit.key == selected
            follow = self._followed.get(unit.key)
            colour = follow.colour if follow is not None else colours["ink" if mine else "muted"]
            double = follow is not None and follow.double
            widest = self.trail_widest(unit) * k
            drawn, lines = [], []
            for (style, band), path in sorted(stroke.paths.items(), key=lambda kv: kv[0][1]):
                width = trails.width_of(band, widest, TRAIL_THINNEST_PX * k)
                if style != trails.SOLID:
                    width = max(width, GAP_LEAST_PX * k)
                # Doubled where the trail is a solid line only: the second
                # pass is solid, and along a dashed or dotted stretch (a
                # gap in the log, a teleport) it rubbed a line out of the
                # grid and the other trails between the dashes
                if double and band > 0 and style == trails.SOLID:
                    width = max(width, DOUBLE_LEAST_PX * k)
                    drawn.append((width, path))
                lines.append((width, style, path))
            if self._shade is not None and follow is not None:
                smooth = painter.testRenderHint(QPainter.Antialiasing)
                painter.setRenderHint(QPainter.Antialiasing, False)
                for width, style, path in lines:
                    painter.setPen(pen_of(colours["base"], width, style, 2 * EDGE_PX * k))
                    painter.drawPath(path)
                painter.setRenderHint(QPainter.Antialiasing, smooth)
            for width, style, path in lines:
                painter.setPen(pen_of(colour, width, style))
                painter.drawPath(path)
            for width, path in drawn:
                painter.setPen(pen_of(colours["base"], width * DOUBLE_GAP))
                painter.drawPath(path)
        painter.restore()

    def unit_at(self, pos) -> Placed | None:
        """The drawn unit a click at *pos* finds (_found_at)."""
        return self._found_at(pos)[0]

    def _found_at(self, pos) -> tuple[Placed | None, bool]:
        """(the drawn unit a click at *pos* finds, whether by its icon
        alone), as it is drawn: the selected unit (on top of all), a member
        of a pile (at its place in the badge), the topmost unit whose mark
        holds the point, else the player whose icon does, the last painted
        first: in the isometric view the nearest, a piled player's too."""
        point = QPointF(pos)
        singles, piles = self.layout()
        selected = self._scene.selected if self._scene is not None else None

        def hits(item, at):
            return math.hypot(at.x() - point.x(), at.y() - point.y()) <= item.hit
        for item in singles:
            if item.unit.key == selected and hits(item, item.point):
                return item, False
        for pile in reversed(piles):
            for member, cell, box in zip(pile.members, pile.cells, pile.boxes):
                if box.contains(point):
                    return member._replace(point=cell), False
            if pile.rect.contains(point):
                return None, False
        for item in reversed(singles):
            if hits(item, item.point):
                return item, False
        # A buff's icon, and a player's own, are theirs too, where no mark is
        for item in singles:
            spot = self._buff_spots.get(item.unit.key)
            if spot is not None and spot.contains(point):
                return item, True
        for item, _face, box in reversed(self.icon_boxes(singles, piles)):
            if box.contains(point):
                return item, True
        return None, False

    def icon_boxes(self, singles=None, piles=None) -> list:
        """(Placed, player_icons.Face, its square) for each numbered player
        drawn on their own who has an icon to show (see the module), in
        painting order. In the isometric view (positions_tilt) the members
        of the *piles* have theirs too, and the order is far to near, the
        selected player's last. Every icon stands over its own player's
        place, in both views, whatever badge is near: it is the badge that
        keeps off the icons in the isometric view (layout), and where it
        cannot, or would go far for it, it is drawn over them
        (positions_tilt has what moving an icon off a badge did). None while
        a buff is picked, whose icon is in their place (#678). *singles* and
        *piles*: layout()'s, worked out where they are None."""
        if self._buff is not None:
            return []
        if singles is None:
            singles, piles = self.layout()
        players = [item for item in singles if item.unit.mark == MARK_PLAYER]
        if self._isometric:
            if piles is None:   # what is painted is what a click finds, whoever asks
                piles = self.layout()[1]
            selected = self._scene.selected if self._scene is not None else None
            players += [member for pile in piles for member in pile.members]
            players.sort(key=lambda item: (item.unit.key == selected, item.point.y()))
        out = []
        look = self._icon_look()
        for item in players:
            icon = self._icon_of(item, *look)
            if icon is not None:
                out.append((item, *icon))
        return out

    def _icon_look(self) -> tuple:
        """(an icon's side, how far its nearest edge is from its player's
        place, whether the canvas is dark): what every icon of a picture
        shares (_icon_of)."""
        r = self.radius()
        return round(ICON_RADII * r * self._icon_size / 100), r + scaled_px(ICON_GAP_PX), self.dark()

    def _icon_of(self, item: Placed, side, gap, dark):
        """(the player_icons.Face, its square) of the icon over a numbered
        player's place, None for a player with none to show; *side*, *gap*
        and *dark* are _icon_look's. The square depends on the player's own
        place, the icons' size and the canvas alone: no other unit, badge
        or icon moves it."""
        face = player_icons.face(item.unit.name, self._names, side, dark,
                                 muted=item.unit.look in (DEAD, LOST))
        if face is None:
            return None
        # A mark's margin is less than half a big icon
        x = max(0.0, min(item.point.x() - side / 2, self.width() - side))
        y = item.point.y() - gap - side
        if y < 0:
            y = item.point.y() + gap
        # Nor the foot of a low picture: over the mark there, under it
        y = max(0.0, min(y, self.height() - side))
        return face, QRectF(round(x), round(y), side, side)

    def _icon_squares(self, placed) -> dict:
        """Unit key -> the square of its icon, for each numbered player among
        *placed* with one to show: what icon_boxes gives for them in the
        isometric view, alone or in a pile, worked out before the piles'
        badges are placed, which keep off them. None while a buff is picked,
        as there."""
        if self._buff is not None:
            return {}
        out = {}
        look = self._icon_look()
        for item in placed:
            if item.unit.mark == MARK_PLAYER:
                icon = self._icon_of(item, *look)
                if icon is not None:
                    out[item.unit.key] = icon[1]
        return out

    def _paint_icons(self, painter, singles, piles=None) -> None:
        """The players' icons (icon_boxes). In the isometric view each is
        painted at ICON_OPACITY, the selected player's in full: the
        painter's opacity round the picture, which is kept as it is. They
        are painted over the trails there, and under them seen from above
        (paintEvent)."""
        ratio = self.devicePixelRatioF()
        kept = max(1, round(ICON_KEPT_PX / ratio))
        selected = self._scene.selected if self._scene is not None else None
        painter.save()
        painter.setRenderHint(QPainter.SmoothPixmapTransform)
        for item, face, box in self.icon_boxes(singles, piles):
            if face.icon.moves and face.side > kept:   # paused too: it must not change its look
                face = face._replace(side=kept)
            if self._isometric:
                painter.setOpacity(1.0 if item.unit.key == selected else ICON_OPACITY)
            painter.drawImage(box, player_icons.image(
                face if self._moving else face._replace(moves=False), ratio))
        painter.restore()

    # ---- the picked buff (#678) ----

    def _place_buffs(self, singles, r: float) -> dict:
        """Selection key -> the square of the buff's icon, its outline with
        it, for each numbered player drawn on their own who has the buff:
        centred over their mark, clear of all that is round it. Where that is
        over the canvas's top, or on another unit's mark, an icon placed
        before it, a note or the view's buttons, it goes below the mark, to
        its right or to its left, the first that is free; where none is, the
        one where it lies least deep in another thing, and it is painted
        under the marks (see the module). The selected player's has the first
        choice, then the ticked ones', then by number, so which side one
        takes does not hang on who is drawn over whom. A mark counts to where
        a damage shield's arc would end, shield or not, so that no icon moves
        as one comes and goes. While the fight plays, an icon placed at the
        last layout keeps its side by the rules of 'The side it keeps' in
        the module, which is what self._buff_sides is for: key -> (side,
        the scene's t when it took it)."""
        marks = self._buff[1]
        ratio, selected = self.devicePixelRatioF(), self._scene.selected
        side, room = 2 * r + scaled_px(BUFF_LINE_PX), QRectF(self.rect())
        edges = {item.unit.key: portal_reach(item.unit.mark, r, item.unit.key == selected) if item.unit.inside
                 else mark_edge(item.unit.mark, r, item.unit.key == selected) for item in singles}
        fixed = [box for box, _offset, _text in self.note_lines()] + self._overlay_taken()
        boxes = list(fixed)
        out: dict = {}
        around = [(item.unit.key, item.point.x(), item.point.y(), edges[item.unit.key]) for item in singles]

        def depth(box, key) -> float:
            """How deep *box* lies in the thing it is deepest in, 0 where it is
            free."""
            deep = 0.0
            for other in boxes:
                if box.intersects(other):
                    part = box.intersected(other)
                    deep = max(deep, min(part.width(), part.height()))
            left, top, right, bottom = box.getCoords()
            for other, x, y, edge in around:
                if other != key:
                    deep = max(deep, edge - math.hypot(max(left - x, 0.0, x - right), max(top - y, 0.0, y - bottom)))
            return deep
        having = [item for item in singles if item.unit.mark == MARK_PLAYER and item.unit.key in marks]
        having.sort(key=lambda item: (item.unit.key != selected, item.unit.key not in self._followed,
                                      item.unit.number))
        def on_side(tried, places, key, at):
            """(how deep, the box) of *key*'s icon on side *at* of *places*,
            worked out once (*tried*); None where the canvas has no room
            for it."""
            if tried[at] is None:
                left, top, up = places[at]
                box = QRectF(round(left * ratio) / ratio, up(top * ratio) / ratio, side, side)
                tried[at] = (depth(box, key), box) if room.contains(box) else ()
            return tried[at] or None

        def may_stay(there) -> bool:
            """Whether the icon may stay *there* though something lies on
            it: never on a note or the view's buttons, which do not move
            away again."""
            return there is not None and not any(there[1].intersects(other) for other in fixed)
        sides: dict = {}
        keep, back, now = BUFF_KEEP_SHARE * side, BUFF_BACK_SHARE * side, self._scene.t
        dwell = BUFF_DWELL_MS * self._pace
        for item in having:
            key, x, y = item.unit.key, item.point.x(), item.point.y()
            away = edges[key] + scaled_px(BUFF_GAP_PX)
            places = ((x - side / 2, y - away - side, math.floor), (x - side / 2, y + away, math.ceil),
                      (x + away, y - side / 2, round), (x - away - side, y - side / 2, round))
            tried = [None] * len(places)
            # The side it had at the last layout, while it is not deep in
            # anything there; from another side back above once there is
            # room to spare (see the module, 'The side it keeps')
            (kept, since), best = self._buff_sides.get(key, (None, now)), None
            if not self._moving or now < since:
                # A still picture, or a jump back: placed afresh
                kept, since = None, now
            settled = now - since >= dwell
            if kept is not None and not settled:
                there = on_side(tried, places, key, kept)
                if may_stay(there):
                    best = (*there, kept)
            if best is None and kept:
                above = on_side(tried, places, key, 0)
                if above is not None and not above[0] and not depth(
                        above[1].adjusted(-back, -back, back, back), key):
                    best = (*above, 0)
            if best is None and kept is not None:
                there = on_side(tried, places, key, kept)
                if may_stay(there) and there[0] <= keep:
                    best = (*there, kept)
            if best is None:
                for at in range(len(places)):
                    there = on_side(tried, places, key, at)
                    if there is not None and (best is None or there[0] < best[0]):
                        best = (*there, at)
                        if not there[0]:
                            break
            boxes.append(best[1])
            out[key] = best[1]
            sides[key] = (best[2], since if best[2] == kept else now)
        self._buff_sides = sides
        return out

    def _member_buff(self, cell: QPointF) -> QRectF:
        """The square of the buff's icon over a member of a badge, the middle
        of whose role's icon is *cell*: as wide as that one, its outline with
        it, a little smaller than over a mark of its own."""
        r = self.radius()
        return QRectF(cell.x() - r, cell.y() - 3 * r - scaled_px(BUFF_ROLE_GAP_PX), 2 * r, 2 * r)

    def buff_boxes(self, singles=None, piles=None) -> list:
        """(selection key, its square) of each icon of the picked buff that
        is drawn, in painting order: over the players on their own, then over
        the members of the badges. *singles* and *piles*: those of the last
        layout(), which is asked where they are None."""
        if self._buff is None:
            return []
        if singles is None or piles is None:
            singles, piles = self.layout()
        spots, marks = self._buff_spots, self._buff[1]
        out = [(item.unit.key, spots[item.unit.key]) for item in singles if item.unit.key in spots]
        return out + [(member.unit.key, self._member_buff(cell)) for pile in piles
                      for member, cell in zip(pile.members, pile.cells) if member.unit.key in marks]

    def _paint_buff(self, painter, colours, key: str, box: QRectF) -> None:
        """The icon over the unit *key*, its picture scaled once for its size
        on this screen: a smooth scaling for each of twelve at every frame of
        playback cost 0.08 to 0.10 ms, as much as drawing them does."""
        image, marks = self._buff
        ratio = self.devicePixelRatioF()
        side = buff_inner(box, ratio)
        picture = self._buff_pictures.get(side)
        if picture is None:
            picture = image.scaled(side, side, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
            picture.setDevicePixelRatio(1.0)
            self._buff_pictures[side] = picture
        draw_buff(painter, colours, box, picture, marks[key], ratio)

    def point_of(self, key: str) -> QPointF | None:
        """Where the unit *key* is drawn (in its pile's badge when piled),
        None when it is not drawn."""
        singles, piles = self.layout()
        for pile in piles:
            for member, cell in zip(pile.members, pile.cells):
                if member.unit.key == key:
                    return cell
        for item in singles:
            if item.unit.key == key:
                return item.point
        return None

    # ---- events ----

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton:
            item, by_icon = self._found_at(event.position())
            if item is not None and not by_icon:
                self.unit_clicked.emit(item.unit.key)
                event.accept()
                return
            if self.transform() is not None:
                # On no mark: a drag that may follow pans the view; with
                # none, an icon pressed selects its player at the release
                self._icon_pressed = item.unit.key if item is not None else None
                self._press = (QPointF(event.position()), QPointF(event.position()))
                self._dragged = False
                event.accept()
                return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:
        press = self._press
        if press is not None and event.buttons() & Qt.LeftButton:
            origin, last = press
            here = QPointF(event.position())
            if not self._dragged and math.hypot(here.x() - origin.x(), here.y() - origin.y()) < DRAG_SLOP_PX:
                event.accept()
                return
            if not self._dragged:
                self._dragged = True
                self.setCursor(Qt.ClosedHandCursor)
            # By the move since the last, at the scale in force: a wheel
            # zoom in the middle of a drag is kept
            self._press = (origin, here)
            self.pan_by(here.x() - last.x(), here.y() - last.y())
            event.accept()
            return
        if self._stack is not None:
            self._move_in_stack(QPointF(event.position()))
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and (self._press is not None or self._dragged):
            clicked = self._icon_pressed if self._press is not None and not self._dragged else None
            self._press = self._icon_pressed = None
            if self._dragged:
                self._dragged = False
                self.unsetCursor()
            event.accept()
            if clicked is not None:
                self.unit_clicked.emit(clicked)
            return
        super().mouseReleaseEvent(event)

    def mouseDoubleClickEvent(self, event) -> None:
        """A double-click on no mark fits the view again."""
        if event.button() == Qt.LeftButton:
            item, by_icon = self._found_at(event.position())
            if item is None or by_icon:
                self.reset_view()
                event.accept()
                return
        super().mouseDoubleClickEvent(event)

    def wheelEvent(self, event) -> None:
        """The wheel zooms at the pointer, ZOOM_STEP a notch."""
        steps = event.angleDelta().y() / 120
        if steps == 0 or self.transform() is None:
            event.ignore()
            return
        self.zoom_by(ZOOM_STEP ** steps, event.position())
        event.accept()

    # ---- a stack of icons pointed at (#555, positions_stacks) ----

    def update(self, *args) -> None:
        """Painted again: what the picture shows is another now, so the
        icons of a stack that are up are of the last one, and go. Every
        change of the canvas's comes through here, a step, the first frame
        of playback, a zoom, Hide names; Qt's own repaints, of a part some
        window uncovered, do not."""
        self.close_stack()
        super().update(*args)

    def stacks(self) -> list:
        """The stacks of players' icons (positions_stacks.Stack) of the
        isometric view; none seen from above."""
        if not self._isometric:
            return []
        singles, piles = self.layout()
        r = self.radius()
        return stacks.stacks_of(self.icon_boxes(singles, piles), piles, lambda item: self._extent(item, r))

    def stack_shown(self):
        """The Stack whose icons are up, None for none. Hide names closes
        the window itself (MainWindow._toggle_hide_names)."""
        return self._stack if self._stack_tip is not None and self._stack_tip.isVisible() else None

    def close_stack(self) -> None:
        if self._stack is not None:
            self._stack = self._stack_ground = None
            self._elsewhere.stop()
            self.setMouseTracking(False)
            self._stack_tip.hide()

    def _in_stack(self, pos: QPointF) -> bool:
        """Whether a stack's icons are up and *pos* is in the shape round
        all that is the stack's."""
        return self.stack_shown() is not None and self._stack_ground.containsPoint(pos, Qt.WindingFill)

    def _open_stack(self, pos: QPointF, on_screen: QPoint, item: Placed | None) -> bool:
        """The pointer rests at *pos*, on the unit *item*: whether that is
        on a stack, whose icons are then up."""
        if self._moving:
            return False
        every = self.stacks()
        if item is None:
            found = next((stack for stack in every if any(badge.contains(pos) for badge in stack.badges)), None)
        else:
            found = next((stack for stack in every if item.unit.key in stack.who()), None)
        if found is None:
            return False
        QToolTip.hideText()
        ground = stacks.around(found.boxes)
        if self._stack_tip is None:
            self._stack_tip = stacks.StackTip(self)
        # The pointer's screen: a window can stand on two
        area = (QGuiApplication.screenAt(on_screen) or self.screen()).availableGeometry()
        # Of its players, and of whoever else stands in the shape round them.
        # One who stands beside it with their mark or icon reaching in is left
        # out: words of theirs longer than all of these are cut short
        words = [self.hover_words(unit) for unit, _face in found.members]
        words += [self.hover_words(other.unit) for other in self.placed()
                  if ground.containsPoint(other.point, Qt.WindingFill)]
        self._stack_tip.fill(found, self.hover_words(item.unit) if item is not None else "", words,
                             self.font(), self.colours(), area.width())
        corner = self.mapToGlobal(QPoint(0, 0))
        self._stack_tip.move(stacks.spot(self._stack_tip.size(),
                                         [box.translated(corner) for box in found.boxes],
                                         on_screen, area, scaled_px(stacks.AWAY_PX)))
        self._stack, self._stack_ground = found, ground
        self._other_badges = [badge for stack in every if stack is not found for badge in stack.badges]
        self.setMouseTracking(True)   # to see the pointer leave
        self._stack_tip.show()
        return True

    def _move_in_stack(self, pos: QPointF) -> None:
        """The pointer went to *pos* with a stack's icons up: off the
        stack they go, and in it the words are the unit's there. One that is
        not of the stack, a boss between the icons and the badge, has its own
        hover once the pointer has rested on it as long as for a first one,
        and so has another stack's badge, between its numbers too.
        Qt asks for a hover 20 ms after a move when one was up a moment ago:
        by that the icons went on the way to the badge, and came again."""
        if not self._in_stack(pos):
            self.close_stack()
            return
        item = self.unit_at(pos)
        if item is None:
            other = any(badge.contains(pos) for badge in self._other_badges)
        else:
            self._stack_tip.say(self.hover_words(item.unit))
            other = item.unit.key not in self._stack.who()
        if other:
            self._elsewhere_at = pos
            self._elsewhere.start(self.style().styleHint(QStyle.SH_ToolTip_WakeUpDelay, None, self))
        else:
            self._elsewhere.stop()

    def _rest_elsewhere(self) -> None:
        pos = self._elsewhere_at
        self.close_stack()
        self._hover(pos, self.mapToGlobal(pos.toPoint()))

    def _hover(self, pos: QPointF, on_screen: QPoint) -> bool:
        """The pointer rests at *pos*: whether there is something to say."""
        if self._in_stack(pos):
            return True     # _move_in_stack has the say
        self.close_stack()
        item = self.unit_at(pos)
        if self._open_stack(pos, on_screen, item):
            return True
        if item is None:
            QToolTip.hideText()
            return False
        QToolTip.showText(on_screen, self.tooltip_text(item.unit), self)
        return True

    def event(self, event) -> bool:
        if self._stack is not None and event.type() in ENDS_STACK:
            self.close_stack()
        if event.type() == QEvent.ToolTip:
            if not self._hover(QPointF(event.position() if hasattr(event, "position") else event.pos()),
                               event.globalPos()):
                event.ignore()
            return True
        return super().event(event)

    def tooltip_text(self, unit: UnitAt) -> str:
        """A marker's hover (hover_words), drawn letter for letter."""
        return plain_tip(self.hover_words(unit))

    def hover_words(self, unit: UnitAt) -> str:
        """Who, their role in a word, then how they are."""
        name = self._names.text(unit.name) or "Unannounced unit"
        who = f"{unit.number} {name}" if unit.number is not None else name
        state = unit.state
        parts = [who]
        if unit.mark == MARK_PLAYER and unit.role in role_icons.NAMES:
            parts.append(role_icons.NAMES[unit.role])
        if state is not None and state.health_max > 0:
            parts.append(f"{share_text(state.health, state.health_max)} health")
        if unit.inside:
            parts.append(IN_PORTAL)
        if unit.look == DEAD:
            parts.append("dead")
        elif unit.look in (STALE, LOST) and unit.age is not None:
            parts.append(age_words(unit))
        return " · ".join(parts)

    def changeEvent(self, event) -> None:
        if event.type() in (QEvent.FontChange, QEvent.ApplicationFontChange):
            self._place_overlay()
            self.update()
        super().changeEvent(event)

    def _overlay_taken(self) -> list:
        rect = self.overlay_rect()
        return [rect] if rect is not None else []

    # ---- painting ----

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setRenderHint(QPainter.TextAntialiasing)
        colours = self.colours()
        painter.fillRect(self.rect(), colours["base"])
        if self._scene is None:
            self._paint_message(painter, colours)
            return
        at = self.transform()
        if at is not None:
            self._paint_ground(painter, colours, at)
        singles, piles = self.layout()
        if at is not None and self._walls is not None:
            self._paint_walls(painter, colours, at, singles, piles)
        # The addons' markers on the ground and the walls, and on the blue of
        # a Deluge, which is ground too, under all else (#532)
        self._paint_blasts(painter, colours)
        self._paint_markers(painter)
        self._paint_blast_rims(painter, colours)
        if self._isometric:
            # The trails lie on the ground and the icons stand on it: an
            # icon is painted over the trails, which show faintly through
            # it (ICON_OPACITY). Painted the other way, every player's trail
            # of a whole fight left little of an icon to see
            self._paint_trails(painter, colours)
            self._paint_icons(painter, singles, piles)
        else:
            # The players' icons under everything but the ground, the walls
            # and the addons' markers: they are never what the picture is
            # read by
            self._paint_icons(painter, singles, piles)
            # Over the grid, under the notes, the labels, the badges and the marks
            self._paint_trails(painter, colours)
        # Under the units: a note may be covered, never a unit
        self._paint_notes(painter, colours)
        r = self.radius()
        number = number_font(self.font())
        small = QFont(self.font())
        selected = self._scene.selected
        tilted = self._isometric
        # Each moved badge's line and dot under the marks and the badges, and
        # again on the box of each other badge they cross, under its players: a
        # number is never under one (_paint_pile_line, _lines_across)
        # So too seen from above with someone in a portal: there a badge steps
        # off the mark of a player of the other world, on whom its dot would lie
        lines_first = tilted or any(item.unit.inside for item in singles) or any(
            pile.members[0].unit.inside for pile in piles)
        moved = [pile for pile in piles if not pile.rect.contains(pile.centre)] if lines_first else []
        for pile in moved:
            self._paint_pile_line(painter, colours, pile)
        # The players after the rest, as _rank has them: first what is round
        # each, then their bodies, so that no ring lies on another's number
        for item in singles:   # under every mark: a pool never lies on another's
            if item.unit.inside:
                draw_pool(painter, colours, item.point.x(), item.point.y(),
                          portal_reach(item.unit.mark, r, item.unit.key == selected))
        # Under every mark and over the pools: with no side free, an icon may
        # lie under a mark, never on one (_place_buffs)
        for item in singles:
            if item.unit.key in self._buff_spots:
                self._paint_buff(painter, colours, item.unit.key, self._buff_spots[item.unit.key])
        alone = [item for item in singles if item.unit.key != selected]
        players = [item for item in alone if item.unit.mark == MARK_PLAYER]
        for item in alone:
            if item.unit.mark != MARK_PLAYER:
                self._paint_unit(painter, colours, item, r, number, small, False)
        for item in players:
            self._paint_rings(painter, colours, item, r, False)
        for item in players:
            self._paint_unit(painter, colours, item, r, number, small, False, rings=False)
        for pile in piles:
            self._paint_pile(painter, colours, pile, r, number, not lines_first,
                             self._lines_across(pile, moved) if moved else ())
        # The labels keep off the markers and the badges where they can
        taken = [self._extent(item, r) for item in singles] + [pile.rect for pile in piles]
        taken += [box for box, _offset, _text in self.note_lines()]
        taken += self.trail_head_boxes() + self._overlay_taken()
        taken += self._paint_blast_words(painter, colours, taken)
        taken += self._paint_boss_names(painter, colours, singles, r, taken)
        # Each ticked unit's name (#302), then the selected unit's, on top;
        # a boss's name is beside it already (_paint_boss_names)
        for item in self.labelled(singles):
            if item.unit.key == selected:
                self._paint_unit(painter, colours, item, r, number, small, True)
                if item.unit.mark == MARK_BOSS:
                    continue
            box = self._paint_label(painter, colours, item, r, taken,
                                    self._followed.get(item.unit.key), item.unit.key == selected)
            if box is not None:
                taken.append(box)

    def labelled(self, singles=None) -> list:
        """The drawn units (Placed) with a name beside them, in painting
        order: the ticked ones other than bosses (#302), then the selected
        unit, a boss too (its mark is painted then, its name by
        _paint_boss_names). The ticked ones in _named's order, the same in
        both views."""
        if singles is None:
            singles = self.layout()[0] if self._scene is not None else []
        selected = self._scene.selected if self._scene is not None else None
        ticked = [item for item in singles if item.unit.key in self._followed
                  and item.unit.key != selected and item.unit.mark != MARK_BOSS]
        return self._named(ticked) + [item for item in singles if item.unit.key == selected]

    def message_layout(self) -> tuple[QRectF, Qt.AlignmentFlag]:
        """(the room, the flags) the message is drawn in: centred, or from
        the top when it is taller than the room, so its first line, which
        says what happened, stays while the end of a long list of places
        tried is cut."""
        pad = scaled_px(16)
        room = QRectF(self.rect()).adjusted(pad, pad, -pad, -pad)
        flags = Qt.AlignCenter | Qt.TextWordWrap
        need = QFontMetricsF(self.font()).boundingRect(room, int(flags), self._message)
        if need.height() > room.height():
            flags = Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap
        return room, flags

    def _paint_message(self, painter, colours) -> None:
        if not self._message:
            return
        painter.setPen(colours["ink"])
        painter.setFont(self.font())
        room, flags = self.message_layout()
        painter.drawText(room, flags, self._message)

    def _paint_ground(self, painter, colours, at) -> None:
        """The surface, the grey map on it (positions_shade) and the grid."""
        if self._shade is not None:
            self._shade.paint(painter, colours, self.dark(), at, self.size(), self._isometric)
        else:
            painter.fillRect(self.rect(), colours["base"])
        self._paint_grid(painter, colours, *at)

    def _paint_grid(self, painter, colours, scale, ox, oy) -> None:
        if scale <= 0:
            return
        step = next((s for s in GRID_STEPS if s * scale >= scaled_px(56)), GRID_STEPS[-1])
        grid = colours["grid"]
        if self._isometric:
            self._paint_tilted_grid(painter, grid, tilt.Projection(scale, ox, oy, True), step)
            return
        x = math.floor((-ox / scale) / step) * step
        while ox + x * scale <= self.width():
            painter.fillRect(QRectF(ox + x * scale, 0, 1, self.height()), grid)
            x += step
        y = math.floor((-oy / scale) / step) * step
        while oy + y * scale <= self.height():
            painter.fillRect(QRectF(0, oy + y * scale, self.width(), 1), grid)
            y += step

    def _paint_tilted_grid(self, painter, grid, view, step: float) -> None:
        """The grid of the isometric view: the same lines of the map, which
        are slanted there, over the part of it the canvas shows, a pixel
        wide as seen from above. Not smoothed: a line of this view goes two
        pixels across to one up, which draws as even steps with no smoothing,
        and smoothed the lines were most of what the view cost over the flat
        one at a pixel ratio of 2 (2.6 to 7.2 ms of a repaint at 1407 x
        1123, against 0.5 to 1.1 ms plain and the flat grid's 0.5 to 2.2)."""
        x0, x1, y0, y1 = view.map_bounds(self.width(), self.height())
        lines = []
        x = math.floor(x0 / step) * step
        while x <= x1:
            lines.append(QLineF(QPointF(*view.point(x, y0)), QPointF(*view.point(x, y1))))
            x += step
        y = math.floor(y0 / step) * step
        while y <= y1:
            lines.append(QLineF(QPointF(*view.point(x0, y)), QPointF(*view.point(x1, y))))
            y += step
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing, False)
        painter.setPen(_pen(grid, 1.0))
        painter.drawLines(lines)
        painter.restore()

    def _paint_walls(self, painter, colours, at, singles, piles) -> None:
        """The walls (positions_walls), then the ground again where the marks
        keep them off. In the isometric view the walls' own stroke is cut
        to the canvas less the gaps instead, which leaves the same picture:
        the ground and the grid's slanted lines painted again under the
        gaps took 14 to 17 ms there (positions_tilt)."""
        size, sharp = self.size(), self.devicePixelRatioF()
        if self._isometric:
            room = QPainterPath()
            room.addRect(QRectF(self.rect()))
            painter.save()
            painter.setClipPath(room.subtracted(self.wall_gaps(singles, piles)))
            self._walls.paint(painter, colours, self.dark(), at, size, sharp, True)
            painter.restore()
            return
        self._walls.paint(painter, colours, self.dark(), at, size, sharp)
        painter.save()
        painter.setClipPath(self.wall_gaps(singles, piles))
        self._paint_ground(painter, colours, at)
        painter.restore()

    def _paint_markers(self, painter) -> None:
        """The addons' markers of the moment's map (positions_markers), on
        the ground through the view's projection or upright on it. Nothing
        without them, and nothing of the canvas keeps off them or is moved
        by them."""
        view = self.projection() if self._markers is not None else None
        if view is not None:
            self._markers.paint(painter, view, self.size(), self.devicePixelRatioF(), self.font(),
                                self._names, self.dark())

    def blast_outlines(self) -> list:
        """[(the moment's Blast, its circle on the canvas), ...]"""
        view = self.projection() if self._scene is not None and self._scene.blasts else None
        if view is None:
            return []
        turns = [math.tau * k / BLAST_CORNERS for k in range(BLAST_CORNERS)]
        return [(blast, QPolygonF([QPointF(*view.point(blast.x + blast.reach * math.cos(turn),
                                                       blast.y + blast.reach * math.sin(turn)))
                                   for turn in turns])) for blast in self._scene.blasts]

    def _paint_blasts(self, painter, colours) -> None:
        """Where players exploded with Deluge: one tint of the ground for
        them all, under the addons' markers as the ground is."""
        circles = self.blast_outlines()
        if not circles:
            return
        ground = QPainterPath()
        ground.setFillRule(Qt.WindingFill)
        for _blast, outline in circles:
            ground.addPolygon(outline)
        painter.fillPath(ground, _strong(colours["blast_ground"], BLAST_TINT * max(blast.left for blast, _ in circles)))

    def _paint_blast_rims(self, painter, colours) -> None:
        """Each one's rim, over the addons' markers: how far it reached is
        seen where a large one covers the ground."""
        for blast, outline in self.blast_outlines():
            painter.setBrush(Qt.NoBrush)
            painter.setPen(_pen(_strong(colours["blast"], blast.left), scaled_px(BLAST_RIM_PX)))
            painter.drawPolygon(outline)

    def _paint_blast_words(self, painter, colours, taken: list) -> list:
        """Who it was, over the top of each circle that is in the picture and
        off what is *taken*; the boxes used."""
        metrics, used, seen = QFontMetricsF(self.font()), [], QPolygonF(QRectF(self.rect()))
        painter.setFont(self.font())
        for blast, outline in self.blast_outlines():
            if not outline.intersects(seen):
                continue
            text, around = blast_text(blast, self._names), outline.boundingRect()
            box = self._place(metrics.horizontalAdvance(text) + scaled_px(10), metrics.height() + 4,
                              QRectF(around.center().x(), around.top(), 1, 1), taken + used)
            painter.setPen(_pen(colours["blast"], 1.0))
            painter.setBrush(colours["base"])
            painter.drawRoundedRect(box, 4, 4)
            painter.setPen(colours["ink"])
            painter.drawText(box, Qt.AlignCenter, text)
            used.append(box)
        return used

    def wall_gaps(self, singles, piles) -> QPainterPath:
        """Where no wall is drawn: positions_walls.GAP_PX round each mark's
        outer edge, as _paint_unit draws it, its ring, shield arc, nose and
        arrow with it, round each badge, and round the dot where the players
        of a badge that moved aside stand. A badge's gap starts a pixel out
        from its box: its 1 px outline is drawn on the box's edge, half of it
        and its soft edge outside. Without that pixel a wall came within the
        gap of the outline where the box fell between two pixels (its left
        edge at x = 432.17, players standing together): the test met it on
        Linux and macOS once #446 made the table's first share its rows'
        width, and on Windows with the table held at 300 px."""
        path = room_walls.gap_path()
        gap, r = scaled_px(room_walls.GAP_PX), self.radius()
        selected = self._scene.selected
        turn = self._turn()
        for item in singles:
            unit, x, y = item.unit, item.point.x(), item.point.y()
            state, mine = unit.state, unit.key == selected
            whole, dead = unit.look in (ALIVE, STALE), unit.look == DEAD
            nose = None   # (its start from the mark's middle, its length, its half width)
            if unit.mark == MARK_PLAYER:
                # A tank's shield, or the ends of a dead player's red cross
                reach = r * (DEAD_CROSS * math.sqrt(2) + 0.09) if dead else r * 1.25 + scaled_px(1)
                if whole and state.health_max > 0:
                    reach = r + scaled_px(RING_GAP_PX) + scaled_px(RING_WIDTH_PX) / 2
                    if state.shield > 0:
                        radius, width = shield_ring(r)
                        reach = radius + width / 2
                if mine:
                    reach = select_ring(r) + SELECT_WIDTH_PX / 2
                nose = (r + scaled_px(NOSE_GAP_PX), scaled_px(NOSE_LENGTH_PX), scaled_px(NOSE_HALF_PX))
            elif unit.mark == MARK_BOSS:
                body = r * BOSS_SCALE
                reach = body + (scaled_px(4) + scaled_px(3) / 2 if whole else 1)
                if dead:
                    reach = max(reach, body * 0.8 * math.sqrt(2) + r * 0.09 + 1)
                if mine:
                    reach = body + scaled_px(SELECT_GAP_PX) + SELECT_WIDTH_PX / 2
                nose = (body + scaled_px(6), scaled_px(8), scaled_px(4.5))
            elif unit.mark == MARK_ADD:
                reach = r * ADD_SCALE * 1.5 + scaled_px(1.3)   # its outline
            else:
                reach = r * 0.75 + scaled_px(1)
            if mine and unit.mark not in (MARK_PLAYER, MARK_BOSS):
                reach = r + 1
            if item.pinned:
                reach = max(reach, r + scaled_px(2) + scaled_px(6))   # its arrow (_paint_pin)
            if unit.inside:
                reach = max(reach, portal_reach(unit.mark, r, mine))
            room_walls.add_gap(path, x, y, reach + gap)
            if nose is not None and whole and not item.pinned:
                start, length, half = nose
                fx, fy = facing(state.heading)
                if turn is not None:   # where draw_nose draws it
                    fx, fy = turn(fx, fy)
                middle = start + length / 2
                room_walls.add_gap(path, x + fx * middle, y + fy * middle,
                                   math.hypot(length / 2, half) + gap)
        for pile in piles:
            edge = gap + 1   # its outline's half pixel out and soft edge
            if pile.members[0].unit.inside:
                edge += scaled_px(PORTAL_RIM_PX) / 2 - 0.5
            path.addRect(pile.rect.adjusted(-edge, -edge, edge, edge))
            if not pile.rect.contains(pile.centre):
                room_walls.add_gap(path, pile.centre.x(), pile.centre.y(), BADGE_DOT_PX + gap)
        return path

    def _paint_rings(self, painter, colours, item: Placed, r: float, selected: bool) -> None:
        """What is round a player's body (draw_rings)."""
        unit, state = item.unit, item.unit.state
        draw_rings(painter, colours, item.point.x(), item.point.y(), r, unit.look, *_shares(state),
                   None if item.pinned else state.heading, selected, self._turn())

    def _paint_unit(self, painter, colours, item: Placed, r: float, number: QFont, small: QFont,
                    selected: bool, rings: bool = True) -> None:
        """A unit's mark; without *rings*, a player's body alone."""
        unit, point = item.unit, item.point
        state = unit.state
        cx, cy = point.x(), point.y()
        turn = self._turn()
        if unit.mark == MARK_PLAYER:
            if rings:
                self._paint_rings(painter, colours, item, r, selected)
            draw_body(painter, colours, cx, cy, r, unit.role, unit.number, unit.look, number)
        elif unit.mark == MARK_BOSS:
            draw_boss(painter, colours, cx, cy, r, unit.look, _shares(state)[0],
                      None if item.pinned else state.heading, selected, turn)
        elif unit.mark == MARK_ADD:
            draw_add(painter, colours, cx, cy, r, unit.look, state.heading, turn)
        else:
            draw_small(painter, colours, cx, cy, r, unit.mark, number)
        if selected and unit.mark not in (MARK_PLAYER, MARK_BOSS):
            painter.setPen(_pen(colours["ink"], SELECT_WIDTH_PX))
            painter.setBrush(Qt.NoBrush)
            painter.drawEllipse(point, r, r)
        if item.pinned:
            self._paint_pin(painter, colours, item, r)

    def _paint_pile(self, painter, colours, pile: Pile, r: float, number: QFont,
                    line: bool = True, across=()) -> None:
        """A pile's badge: its members (draw_member), its outline the
        portal's for those who are in one, and (*line*) a dashed line to
        where they stand when the badge was moved off it. In the isometric
        view, and in both with someone in a portal, the lines are painted
        before this, under the marks and every badge (_paint_pile_line), and
        those that reach into
        this badge's box (*across*: _lines_across; other piles' lines and
        dots, and this pile's own dot beside its edge) once more on the
        box, cut to it, before its players: the box hid them."""
        if pile.members[0].unit.inside:   # theirs are all inside, or none is (layout)
            painter.setPen(_pen(colours["portal"], scaled_px(PORTAL_RIM_PX)))
        else:
            painter.setPen(_pen(colours["muted"], 1.0))
        painter.setBrush(colours["base"])
        painter.drawRoundedRect(pile.rect, scaled_px(5), scaled_px(5))
        if line:
            self._paint_pile_line(painter, colours, pile)
        if across:
            box = QPainterPath()
            box.addRoundedRect(pile.rect, scaled_px(5), scaled_px(5))
            painter.save()
            painter.setClipPath(box)
            for other in across:
                self._paint_pile_line(painter, colours, other)
            painter.restore()
        for member, cell in zip(pile.members, pile.cells):
            unit = member.unit
            draw_member(painter, colours, cell.x(), cell.y(), r, unit.role, unit.number, unit.look,
                        *_shares(unit.state), number, bool(across))
            if self._buff is not None and unit.key in self._buff[1]:
                self._paint_buff(painter, colours, unit.key, self._member_buff(cell))

    def _paint_pile_line(self, painter, colours, pile: Pile) -> None:
        """The dashed line from where a pile's players stand to its badge,
        and the dot there, for a badge that was moved off that place; nothing
        for one that holds it. Seen from above it is painted with its badge,
        over the badges before it, as it always was. In the isometric view
        every pile's is painted before the marks and the badges (paintEvent):
        there a badge hangs under its own players' icons, the next pile's
        place is often under it, and the dot lay on one of its numbers. It
        is painted over the icons and the trails there, as seen from above,
        and under every mark. A badge's box would hide the part that
        crosses it, the dot with it, and the dot of one badge then looked
        like another's: so that part is painted once more on the box, under
        the box's own players (_paint_pile's *across*; positions_tilt
        has how often). Seen from above it is so too while someone is in a
        portal (#568): a badge then steps off the mark of a player of the
        other world who may stand on the very place, and the dot lay on their
        number."""
        if pile.rect.contains(pile.centre):
            return
        edge = QPointF(min(max(pile.centre.x(), pile.rect.left()), pile.rect.right()),
                       min(max(pile.centre.y(), pile.rect.top()), pile.rect.bottom()))
        painter.setPen(_pen(colours["muted"], 1.0, Qt.DashLine))
        painter.drawLine(pile.centre, edge)
        painter.setPen(Qt.NoPen)
        painter.setBrush(colours["muted"])
        painter.drawEllipse(pile.centre, BADGE_DOT_PX, BADGE_DOT_PX)

    def _lines_across(self, pile: Pile, moved) -> list:
        """Those of *moved* (the piles whose badge left its players' place,
        in the isometric view or with someone in a portal; else none) whose
        dashed line or dot reaches into the box of *pile*'s badge: what
        _paint_pile paints once more on that box. Another pile's by the bounds of its line and
        dot, so one that only passes a corner is among them and paints
        nothing there; *pile*'s own where its dot reaches in, its players'
        place a pixel or two outside its badge (its line ends at the box's
        edge)."""
        out, reach = [], BADGE_DOT_PX + 1
        for other in moved:
            x, y, rect = other.centre.x(), other.centre.y(), other.rect
            to_x, to_y = x, y
            if other is not pile:
                to_x = min(max(x, rect.left()), rect.right())
                to_y = min(max(y, rect.top()), rect.bottom())
            if QRectF(QPointF(min(x, to_x) - reach, min(y, to_y) - reach),
                      QPointF(max(x, to_x) + reach, max(y, to_y) + reach)).intersects(pile.rect):
                out.append(other)
        return out

    def _paint_pin(self, painter, colours, item: Placed, r: float) -> None:
        """A small arrow beside a unit pinned to the edge, towards where it
        stands, outside the fitted box: on the canvas, so in the isometric
        view towards its place as that view draws it."""
        view = self.projection()
        if view is None:
            return
        true_x, true_y = view.point(item.unit.state.x, item.unit.state.y)
        dx, dy = true_x - item.point.x(), true_y - item.point.y()
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return
        dx, dy = dx / length, dy / length
        heading = math.atan2(-dx, -dy)
        draw_nose(painter, item.point.x(), item.point.y(), r + scaled_px(2), heading,
                  scaled_px(6), scaled_px(4), colours["muted"])

    def _extent(self, item: Placed, r: float) -> QRectF:
        """The square a drawn unit's mark covers, its ring and nose
        included; for a player on their own with the picked buff, grown to
        hold its icon where the last layout() put it (#678)."""
        reach = {MARK_PLAYER: r + scaled_px(MARK_REACH_PX) + 2,
                 MARK_BOSS: r * BOSS_SCALE + scaled_px(8)}.get(item.unit.mark, r * 0.8)
        if item.unit.inside:
            reach = max(reach, portal_reach(item.unit.mark, r))
        box = QRectF(item.point.x() - reach, item.point.y() - reach, 2 * reach, 2 * reach)
        spot = self._buff_spots.get(item.unit.key)
        return box if spot is None else box.united(spot)

    def _place(self, width: float, height: float, around: QRectF, taken: list,
               sides=("above", "below", "right", "left")) -> QRectF:
        """A label's box beside *around*: the first side where it covers
        nothing in *taken*, kept inside the canvas; else the first side
        moved off what it covers where it can (_avoid). Seen from above
        *around* itself is not counted among *taken*, as it never was: a
        box beside it is clear of it, but one the canvas's edge has pushed
        back in lies on it, and passes for free. So a boss at the canvas's
        foot can have its name on its own mark there. In the isometric view
        *around* is counted, and such a side is passed over: that view's
        fit puts a boss at an edge more often (positions_tilt has the
        measures)."""
        gap = scaled_px(3)
        if not self._isometric:
            taken = [other for other in taken if other != around]
        boxes = []
        for side in sides:
            if side == "above":
                box = QRectF(around.center().x() - width / 2, around.top() - gap - height, width, height)
            elif side == "below":
                box = QRectF(around.center().x() - width / 2, around.bottom() + gap, width, height)
            elif side == "right":
                box = QRectF(around.right() + gap, around.center().y() - height / 2, width, height)
            else:
                box = QRectF(around.left() - gap - width, around.center().y() - height / 2, width, height)
            self._keep_inside(box)
            if not any(box.intersects(other) for other in taken):
                return box
            boxes.append(box)
        return self._avoid(boxes[0], taken)

    def _paint_boss_names(self, painter, colours, singles, r: float, taken: list) -> list:
        """Each drawn boss's name beside it, never hidden, a ticked one's
        with the bar of its colour (#302); the boxes used. The names take
        their places in _named's order, the same in both views."""
        bold = QFont(self.font())
        bold.setBold(True)
        metrics = QFontMetricsF(bold)
        painter.setFont(bold)
        used = []
        for item in self._named(singles):
            if item.unit.mark != MARK_BOSS or not item.unit.name:
                continue
            text = item.unit.name
            follow = self._followed.get(item.unit.key)
            bar = scaled_px(LABEL_BAR_PX) + 1 if follow is not None else 0
            box = self._place(metrics.horizontalAdvance(text) + scaled_px(8) + bar,
                              metrics.height() + 2, self._extent(item, r), taken + used)
            painter.setPen(Qt.NoPen)
            painter.setBrush(colours["base"])
            painter.drawRoundedRect(box, 3, 3)
            if follow is not None:
                self._paint_bar(painter, colours, box, follow)
            painter.setFont(bold)
            painter.setPen(colours["boss"])
            painter.drawText(box.adjusted(bar, 0, 0, 0), Qt.AlignCenter, text)
            used.append(box)
        return used

    def _paint_bar(self, painter, colours, box: QRectF, follow) -> None:
        """A ticked unit's colour down a label's left edge (#302), split
        down its middle for the double stroke, as the trail is."""
        width = scaled_px(LABEL_BAR_PX)
        bar = QRectF(box.left() + 1, box.top() + 1, width, box.height() - 2)
        painter.fillRect(bar, follow.colour)
        if follow.double:
            gap = max(1.0, width * DOUBLE_GAP)
            painter.fillRect(QRectF(bar.center().x() - gap / 2, bar.top(), gap, bar.height()),
                             colours["base"])

    def _paint_label(self, painter, colours, item: Placed, r: float, taken=(), follow=None,
                     strong: bool = True) -> QRectF | None:
        """A unit's name beside it, the selected unit's (*strong*: bold)
        or a ticked one's (*follow*: with the bar of its colour, #302):
        through the Hide names mask, a hidden name drawn as '@' and its
        pixelated stand-in (name_mask), as the pages draw it. The box
        drawn, None for a unit with no name."""
        name = item.unit.name
        if item.unit.mark == MARK_UNKNOWN or not name:
            name = "Unannounced unit" if item.unit.mark == MARK_UNKNOWN else ""
        if not name:
            return None
        bold = QFont(self.font())
        bold.setBold(bool(strong))
        metrics = QFontMetricsF(bold)
        bar = scaled_px(LABEL_BAR_PX) + 1 if follow is not None else 0
        before, hidden, after = label_parts(self._names, name)
        image = None
        if hidden:
            image = mask_image(stand_in(hidden), colours["ink"].name(),
                               max(3.0, bold.pointSizeF() if bold.pointSizeF() > 0 else 9.0),
                               True, bold, self.devicePixelRatioF())
        image_w = image.width() / image.devicePixelRatio() if image is not None else 0.0
        width = (metrics.horizontalAdvance(before) + image_w + metrics.horizontalAdvance(after)
                 + scaled_px(10) + bar)
        height = metrics.height() + 4
        # A pixel clear of the ring a selected unit has
        reach = select_ring(r) if item.unit.mark == MARK_PLAYER else (
            r * BOSS_SCALE if item.unit.mark == MARK_BOSS else r) + scaled_px(SELECT_GAP_PX)
        reach += SELECT_WIDTH_PX / 2 + 1
        around = QRectF(item.point.x() - reach, item.point.y() - reach, 2 * reach, 2 * reach)
        box = self._place(width, height, around, list(taken), ("right", "left", "below", "above"))
        painter.setPen(_pen(colours["muted"], 1.0))
        painter.setBrush(colours["base"])
        painter.drawRoundedRect(box, 4, 4)
        if follow is not None:
            self._paint_bar(painter, colours, box, follow)
        painter.setFont(bold)
        painter.setPen(colours["ink"])
        x = box.left() + scaled_px(5) + bar
        if before:
            painter.drawText(QRectF(x, box.top(), box.width(), height), Qt.AlignLeft | Qt.AlignVCenter,
                             before)
            x += metrics.horizontalAdvance(before)
        if image is not None:
            painter.drawImage(QPointF(x, box.top() + (height - image.height() / image.devicePixelRatio()) / 2),
                              image)
            x += image_w
        if after:
            painter.drawText(QRectF(x, box.top(), box.width(), height), Qt.AlignLeft | Qt.AlignVCenter,
                             after)
        return box

    def note_lines(self) -> list:
        """The notes' lines as drawn: (box, offset, text), top left."""
        notes = self._scene.notes if self._scene is not None else ()
        if not notes:
            return []
        metrics = QFontMetricsF(self.font())
        lines = [(offset_text(n.offset_ms), note_text(n, self._names)) for n in notes[:NOTES_MAX]]
        if len(notes) > NOTES_MAX:
            lines.append(("", f"and {len(notes) - NOTES_MAX} more"))
        offset_w = metrics.horizontalAdvance("+00.0 s") + scaled_px(8)
        height = metrics.height() + scaled_px(2)
        out, y = [], scaled_px(6)
        # Short of the view's buttons where a line would reach them (they
        # sit in the bottom right corner, the notes along the top)
        overlay = self.overlay_rect()
        for offset, text in lines:
            right = self.width() - scaled_px(6)
            if overlay is not None and overlay.top() < y + height and y < overlay.bottom():
                right = overlay.left() - scaled_px(6)
            width = min(max(scaled_px(40), right - scaled_px(6)),
                        scaled_px(5) + offset_w + metrics.horizontalAdvance(text) + scaled_px(8))
            out.append((QRectF(scaled_px(6), y, width, height), offset, text))
            y += height
        return out

    def _paint_notes(self, painter, colours) -> None:
        lines = self.note_lines()
        if not lines:
            return
        small = QFont(self.font())
        metrics = QFontMetricsF(small)
        painter.setFont(small)
        offset_w = metrics.horizontalAdvance("+00.0 s") + scaled_px(8)
        for box, offset, text in lines:
            y, height = box.top(), box.height()
            painter.setPen(Qt.NoPen)
            painter.setBrush(colours["base"])
            painter.drawRect(box)
            painter.setPen(colours["muted"])
            painter.drawText(QRectF(box.left() + scaled_px(5), y, offset_w, height),
                             Qt.AlignLeft | Qt.AlignVCenter, offset)
            painter.setPen(colours["ink"])
            painter.drawText(QRectF(box.left() + scaled_px(5) + offset_w, y,
                                    box.width() - offset_w - scaled_px(5), height),
                             Qt.AlignLeft | Qt.AlignVCenter,
                             metrics.elidedText(text, Qt.ElideRight,
                                                box.width() - offset_w - scaled_px(8)))


def label_parts(names, name: str) -> tuple[str, str, str]:
    """(text before, the hidden part or '', text after) of *name* on the
    canvas: itself when the mask keeps it; else '@' as text, the hidden
    part, whose stand-in (name_mask.stand_in, made from it with its '@')
    is drawn pixelated, so the canvas and the pages show the same word,
    and a companion's "'s Companion" after it (NameMask.html's rule)."""
    if not names.hides(name):
        return name, "", ""
    split = getattr(names, "_split", None)
    hidden, suffix = split(name) if split is not None else (name, "")
    return ("@" if hidden.startswith("@") else ""), hidden, suffix


# ------------------------------------------------------------ boss bars --

class BossBars(QWidget):
    """Each boss's health at the moment, one line each: its name (never
    hidden), a bar in the death recap's health steps over a decorative
    track, and the share with the figures; 'not in the log yet' before
    its first state, 'left' once it has gone. A row is (name, health,
    health max, known): *known* True with a state at the moment, False
    before the boss's first, LEFT after its last unit left. Painted; the
    table and the canvas's description say the same in words.

    At most BOSS_ROWS_MAX lines, so a fight with many boss units still
    fits a 1280x720 screen at 200% text (each line is 40 px there, and
    the window's least height was 520 px plus one line a row: 5 and 6
    rows, as Dreadsail Reef's Reef Guardian and Cloudrest's shades have,
    took 720 and 760 px). Past it the living bosses come first and the
    last line counts the rest, which the table lists; the accessible
    description keeps them all."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows: list = []  # (name, health, health max, known)
        self.setAccessibleName("Boss health")
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)

    def set_bosses(self, rows, describe: bool = True) -> None:
        """Paint *rows*; with *describe* False (a frame of playback, see
        positions_window) the accessible description waits for the next
        call that describes. The layout is asked again only when the
        number of lines changes, which is all the size hint reads."""
        rows = list(rows)
        if rows != self._rows:
            lines = min(len(self._rows), BOSS_ROWS_MAX)
            self._rows = rows
            self.setVisible(bool(rows))
            if min(len(rows), BOSS_ROWS_MAX) != lines:
                self.updateGeometry()
            self.update()
        if describe:
            text = self.accessible_text()
            if text != self.accessibleDescription():
                self.setAccessibleDescription(text)

    def rows(self) -> list:
        return list(self._rows)

    def shown_rows(self) -> tuple[list, int]:
        """(the rows painted, how many more the last line counts): every
        row up to BOSS_ROWS_MAX; past it BOSS_ROWS_MAX - 1 rows, the
        living bosses first, in their order, then the rest."""
        rows = self._rows
        if len(rows) <= BOSS_ROWS_MAX:
            return list(rows), 0
        living = [row for row in rows if row[3] is True and row[2] > 0 and row[1] > 0]
        ordered = living + [row for row in rows if row not in living]
        return ordered[:BOSS_ROWS_MAX - 1], len(rows) - (BOSS_ROWS_MAX - 1)

    def to_come(self, lines: int) -> int:
        """How much higher the bars would be with this many lines, up to
        BOSS_ROWS_MAX."""
        now, most = min(len(self._rows), BOSS_ROWS_MAX), min(lines, BOSS_ROWS_MAX)
        return max(0, round(self._line() * most) - round(self._line() * now))

    def accessible_text(self) -> str:
        return ". ".join(f"{name} {boss_health_text(health, maximum, known)}"
                         for name, health, maximum, known in self._rows)

    def _line(self) -> float:
        return QFontMetricsF(self.font()).height() + scaled_px(4)

    def sizeHint(self) -> QSize:
        lines = min(len(self._rows), BOSS_ROWS_MAX)
        return QSize(scaled_px(320), round(self._line() * lines) + scaled_px(2))

    def minimumSizeHint(self) -> QSize:
        return QSize(scaled_px(160), self.sizeHint().height())

    def changeEvent(self, event) -> None:
        if event.type() in (QEvent.FontChange, QEvent.ApplicationFontChange):
            self.updateGeometry()
            self.update()
        super().changeEvent(event)

    def paintEvent(self, event) -> None:
        if not self._rows:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        colours = colors(is_dark(self), self.palette().color(QPalette.Base))
        bold = QFont(self.font())
        bold.setBold(True)
        metrics, bold_metrics = QFontMetricsF(self.font()), QFontMetricsF(bold)
        line = self._line()
        rows, more = self.shown_rows()
        name_w = min(max(bold_metrics.horizontalAdvance(name) for name, *_ in rows),
                     self.width() * 0.4)
        bar_w = max(scaled_px(60), min(scaled_px(220), self.width() * 0.3))
        bar_h = max(4, scaled_px(8))
        for index, (name, health, maximum, known) in enumerate(rows):
            top = index * line
            painter.setFont(bold)
            painter.setPen(colours["ink"])
            painter.drawText(QRectF(0, top, name_w, line), Qt.AlignLeft | Qt.AlignVCenter,
                             bold_metrics.elidedText(name, Qt.ElideRight, name_w))
            x = name_w + scaled_px(8)
            bar = QRectF(x, top + (line - bar_h) / 2, bar_w, bar_h)
            painter.fillRect(bar, colours["track"])
            if known is True and maximum > 0 and health > 0:
                share = max(0.0, min(1.0, health / maximum))
                painter.fillRect(QRectF(bar.left(), bar.top(), bar.width() * share, bar.height()),
                                 health_color(colours, share))
            painter.setFont(self.font())
            painter.setPen(colours["ink"] if known is True else colours["muted"])
            text_x = bar.right() + scaled_px(8)
            text = boss_health_text(health, maximum, known)
            painter.drawText(QRectF(text_x, top, max(1.0, self.width() - text_x), line),
                             Qt.AlignLeft | Qt.AlignVCenter,
                             metrics.elidedText(text, Qt.ElideRight, max(1.0, self.width() - text_x)))
        if more:
            painter.setFont(self.font())
            painter.setPen(colours["muted"])
            painter.drawText(QRectF(0, len(rows) * line, self.width(), line),
                             Qt.AlignLeft | Qt.AlignVCenter,
                             metrics.elidedText(more_bosses_text(more), Qt.ElideRight, self.width()))


def more_bosses_text(count: int) -> str:
    """The boss bars' last line past BOSS_ROWS_MAX: 'and 3 more bosses (in
    the table)'."""
    return f"and {count} more boss{'' if count == 1 else 'es'} (in the table)"


def boss_health_text(health: int, maximum: int, known) -> str:
    """'80% (99,754,917 of 124,193,032)', 'dead', 'not in the log yet', or
    'left' (*known* LEFT: see BossBars)."""
    if known == LEFT:
        return "left"
    if not known:
        return "not in the log yet"
    if maximum <= 0:
        return ""
    if health <= 0:
        return "dead"
    return f"{share_text(health, maximum)} ({health:,} of {maximum:,})"


# ------------------------------------------------------------ scrub bar --

class ScrubBar(QSlider):
    """The fight from the lead-in to the tail, as a bar the moment is
    chosen on (see the module): the lead-in before BEGIN_COMBAT and the
    tail after END_COMBAT hatched, a cross per death, a dashed line at
    each map change, the moment as a line. A click or a drag asks for a
    moment; focused, Left and Right step a second (Shift: a tenth), Home
    and End go to the ends, PgUp and PgDn to the previous and next death.
    Its slider value is whole seconds into the fight, its description the
    moment in words."""

    moment_requested = Signal(int)  # ms since BEGIN_LOG
    step_requested = Signal(int)    # ms to move by
    death_requested = Signal(int)   # -1 the previous death, 1 the next

    def __init__(self, parent=None):
        super().__init__(Qt.Horizontal, parent)
        self._span = None  # (range start, fight start, fight end, range end), ms
        self._t = 0
        self._deaths: tuple = ()
        self._maps: tuple = ()
        self._dragging = False
        self.setFocusPolicy(Qt.StrongFocus)
        self.setAccessibleName("Moment")
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # A value set from outside (a screen reader setting the slider, as
        # UIA's RangeValue does) asks for that moment; set_moment's own is
        # silent
        self.valueChanged.connect(self._value_set)

    def _value_set(self, value: int) -> None:
        if self._span is not None:
            self.moment_requested.emit(self._span[1] + int(value) * 1000)

    # ---- what it shows ----

    def set_fight(self, range_start: int, start: int, end: int, range_end: int,
                  deaths=(), maps=()) -> None:
        range_end = max(range_end, range_start + 1)
        self._span = (range_start, start, end, range_end)
        self._deaths = tuple(deaths)
        self._maps = tuple(maps)
        self.blockSignals(True)
        self.setRange(math.floor((range_start - start) / 1000), math.ceil((range_end - start) / 1000))
        self.blockSignals(False)
        self.update()

    def set_moment(self, t: int, text: str = "") -> None:
        self._t = int(t)
        if self._span is not None:
            # No valueChanged for the moment's own value; a screen reader
            # still hears the change, an accessibility event and no signal
            self.blockSignals(True)
            self.setValue(round((self._t - self._span[1]) / 1000))
            self.blockSignals(False)
        self.setAccessibleDescription(text)
        self.update()

    def move_to(self, t: int) -> None:
        """The moment's mark alone, for a frame of playback: the slider's
        value and the description, which a screen reader reads, wait for
        set_moment (positions_window's once a second)."""
        self._t = int(t)
        self.update()

    def moment(self) -> int:
        return self._t

    def span(self):
        return self._span

    def deaths(self) -> tuple:
        return self._deaths

    def map_changes(self) -> tuple:
        return self._maps

    # ---- geometry ----

    def _band(self) -> QRectF:
        side = scaled_px(10)
        return QRectF(side, scaled_px(5), max(1.0, self.width() - 2 * side), scaled_px(18))

    def x_of(self, t: int) -> float:
        band = self._band()
        if self._span is None:
            return band.left()
        start, _s, _e, end = self._span
        return band.left() + band.width() * (min(max(t, start), end) - start) / (end - start)

    def t_of(self, x: float) -> int:
        band = self._band()
        if self._span is None:
            return self._t
        start, _s, _e, end = self._span
        share = (x - band.left()) / band.width() if band.width() > 0 else 0.0
        return round(start + max(0.0, min(1.0, share)) * (end - start))

    def sizeHint(self) -> QSize:
        small = QFontMetricsF(self.font())
        return QSize(scaled_px(400), round(scaled_px(5) + scaled_px(18) + scaled_px(4)
                                           + small.height() + scaled_px(4)))

    def minimumSizeHint(self) -> QSize:
        return QSize(scaled_px(160), self.sizeHint().height())

    # ---- events ----

    def keyPressEvent(self, event) -> None:
        key, shift = event.key(), bool(event.modifiers() & Qt.ShiftModifier)
        plain = not (event.modifiers() & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier))
        if plain and key in (Qt.Key_Left, Qt.Key_Right):
            step = 100 if shift else 1000
            self.step_requested.emit(-step if key == Qt.Key_Left else step)
        elif plain and key in (Qt.Key_Home, Qt.Key_End) and self._span is not None:
            self.moment_requested.emit(self._span[0] if key == Qt.Key_Home else self._span[3])
        elif plain and key in (Qt.Key_PageUp, Qt.Key_PageDown):
            self.death_requested.emit(-1 if key == Qt.Key_PageUp else 1)
        else:
            event.ignore()
            return
        event.accept()

    def mousePressEvent(self, event) -> None:
        if event.button() == Qt.LeftButton and self._span is not None:
            self.setFocus(Qt.MouseFocusReason)
            self._dragging = True
            self.moment_requested.emit(self.t_of(event.position().x()))
            event.accept()
            return
        event.ignore()

    def mouseMoveEvent(self, event) -> None:
        if self._dragging and event.buttons() & Qt.LeftButton:
            self.moment_requested.emit(self.t_of(event.position().x()))
            event.accept()
            return
        event.ignore()

    def mouseReleaseEvent(self, event) -> None:
        self._dragging = False
        event.accept()

    def wheelEvent(self, event) -> None:
        event.ignore()

    def changeEvent(self, event) -> None:
        if event.type() in (QEvent.FontChange, QEvent.ApplicationFontChange):
            self.updateGeometry()
            self.update()
        super().changeEvent(event)

    # ---- painting ----

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        colours = colors(is_dark(self), self.palette().color(QPalette.Base))
        band = self._band()
        painter.setPen(_pen(colours["muted"], 1.0))
        painter.setBrush(colours["base"])
        painter.drawRect(band)
        if self._span is None:
            return
        start, fight_start, fight_end, end = self._span
        hatch = QBrush(colours["muted"], Qt.BDiagPattern)
        for lo, hi in ((start, fight_start), (fight_end, end)):
            if hi > lo:
                painter.fillRect(QRectF(self.x_of(lo), band.top(), self.x_of(hi) - self.x_of(lo),
                                        band.height()), hatch)
        painter.setPen(_pen(colours["muted"], 1.0))
        for at in (fight_start, fight_end):
            if start < at < end:
                x = self.x_of(at)
                painter.drawLine(QPointF(x, band.top()), QPointF(x, band.bottom()))
        painter.setPen(_pen(colours["ink"], 1.0, Qt.DashLine))
        for at in self._maps:
            x = self.x_of(at)
            painter.drawLine(QPointF(x, band.top()), QPointF(x, band.bottom()))
        k = band.height() * 0.22
        for at in self._deaths:
            draw_cross(painter, self.x_of(at), band.center().y(), k, colours["damage"],
                       max(1.4, scaled_px(1.6)))
        self._paint_ticks(painter, colours, band, start, fight_start, end)
        x = self.x_of(self._t)
        painter.setPen(_pen(colours["ink"], 2.0))
        painter.drawLine(QPointF(x, band.top() - scaled_px(3)), QPointF(x, band.bottom() + scaled_px(3)))
        knob = scaled_px(4)
        painter.setPen(Qt.NoPen)
        painter.setBrush(colours["ink"])
        painter.drawPolygon(QPolygonF([QPointF(x - knob, band.top() - scaled_px(4)),
                                       QPointF(x + knob, band.top() - scaled_px(4)),
                                       QPointF(x, band.top() + 1)]))
        if self.hasFocus():
            # The bar's own focus mark: Qt's focus frame tints the whole
            # widget in the Fusion style
            painter.setPen(_pen(colours["ink"], 2.0))
            painter.setBrush(Qt.NoBrush)
            painter.drawRoundedRect(band.adjusted(-3, -3, 3, 3), 3, 3)

    def _paint_ticks(self, painter, colours, band, start, fight_start, end) -> None:
        small = QFont(self.font())
        if small.pointSizeF() > 0:
            small.setPointSizeF(small.pointSizeF() * 0.85)
        metrics = QFontMetricsF(small)
        painter.setFont(small)
        label_w = metrics.horizontalAdvance("-00:00") + scaled_px(14)
        span = max(1, end - start)
        step = next((s for s in (5_000, 10_000, 15_000, 30_000, 60_000, 120_000, 300_000, 600_000)
                     if band.width() * s / span >= label_w), 600_000)
        first = math.ceil((start - fight_start) / step) * step
        painter.setPen(colours["muted"])
        at = first
        while fight_start + at <= end:
            x = self.x_of(fight_start + at)
            painter.drawLine(QPointF(x, band.bottom()), QPointF(x, band.bottom() + scaled_px(3)))
            seconds = abs(at) // 1000
            text = f"{'-' if at < 0 else ''}{seconds // 60}:{seconds % 60:02d}"
            painter.drawText(QRectF(x - label_w / 2, band.bottom() + scaled_px(3), label_w,
                                    metrics.height() + 2), Qt.AlignHCenter | Qt.AlignTop, text)
            at += step
