"""
The isometric view of the positions canvas: how a place on the map becomes a
place on the screen, flat or tilted. No Qt here: the canvas
(positions_canvas), the grey map (positions_shade), the walls
(positions_walls) and the small map (positions_map) draw with what this module
works out.

Design: The ground tilted, everything on it upright. A player's icon at 2 to 4
times its size (positions_canvas.ICON_SIZES) is up to 64 px wide at 100% text,
and a group stands close: seen from above, the icons cover each other and the
room. Show's Isometric view turns the ground and leaves what stands on it
upright, as the game's own camera does, so that an icon stands above the mark
at its player's feet and the icons of a group lie behind one another, not on
top of one another. It is off until the reader asks for it, and with it off
every figure here is the flat view's own, to the last digit (the tests hold the
flat arithmetic against the old lines).

The projection is the classic 2:1 isometric one: the map turned 45 degrees,
north to the upper right, and then half as high. A place p, in shares of the
map, is drawn at offset + LINEAR x (scale x p), with LINEAR = ((c, -c),
(c/2, c/2)) and c = cos 45 degrees: east goes down and right, south down and
left, north up and right, west up and left. It is one fixed matrix. The zoom,
a drag and the view that follows the group change the scale and the offset
alone, so a direction on the map is the same direction on the screen at every
moment, and the reader's north does not turn. The log has no height, so
nothing is raised: only the ground is tilted. A step along the map's axes is
0.79 as long on the screen as in the flat view at the same scale, and a square
of the map is a diamond twice as wide as it is high.

On the ground, through the projection: the grey map, the grid, the walls and
the trails. Upright, with only the place they stand on projected: the marks,
the piles' badges, the names, the icons and the arrow of a unit pinned to the
edge. A mark is as large and as round as in the flat view, since
its number is the key to the table. A heading (a mark's nose, an add's point,
the wall's gap for a nose) is turned with the ground and made one long again
(turned): a nose pointing north points up and right.

Far to near. With no height, what stands lower on the screen is nearer. The
kinds keep their order (positions_canvas._DRAW_ORDER: a ticked boss stays
under the players who stand on it), and within the canvas's own rules for a
kind the marks are drawn from the top of the screen down. The icons too, and a
click walks them from the nearest back, so the icon drawn on top is the one a
click finds.

Icons see-through, over the trails, and one for everyone. In this view every
drawn player with a number and an icon has the icon, the players inside a pile
as well, each above their own place: a pile's badge is where the group stands,
and its icons say who is in it. The icons are painted at positions_canvas.ICON_OPACITY of their
strength, so the icon behind another and the ground under both show through;
the selected player's is painted last, in full. Marks, numbers and names are
never faded (positions_canvas: a number on a body at 45% read 3.36:1). The
painter's opacity round each drawImage costs next to nothing: twelve icons of
64 px took 0.33 ms opaque and 0.38 ms see-through.

The trails lie on the ground and the icons stand on it, so here the trails are
painted first and the icons over them (seen from above the icons are painted
first, as they were before there was this view). The other way round the
trails took the icons away: with every player's trail drawn, a mean 31% of an
icon's square was under a trail at 2 times the size and 27% at 4 times for
the whole fight's trails, and up to 99% of one; 11% and 9% for the last 30 s,
and 5% and 4% for the last 10 s (three boss fights of a real Sunspire log, a
moment a second as played, 5,719 icons, the canvas 627 x 711). Under an icon a
trail shows at the 30% the icon lets through, and not at all under the
selected player's. It is the same paint in another order and costs nothing.

No icon moves for a badge: the badge moves. A badge is drawn over the icons,
and at its players' mean place it stood among them, so it covered the foot of
some of their icons, and most of each when twelve players stood on one spot.
Lifting every icon that a badge touched onto the top of that badge was tried
and taken out. Measured on three boss fights of a real Sunspire log (12
players, seven with icons, the canvas 545 x 631, a minute of each in 50 ms
steps, the icons at 1, 2 and 4 times): with the lift, the icon of a player
standing alone was on another group's badge, away from their own mark, in 28
to 55% of the moments, and an icon leapt over 20 px further than its mark moved
269 to 439 times a minute, as badges formed, broke up and changed side. It
also set a pile's icons at one height, on one another: from the highest to the
lowest of a pile's icons was a median 0 to 5 px. With every icon over its own
place there is no such leap, a lone icon was on another's badge in 0 to 4% of
the moments, and a pile's icons span a median 6 to 16 px. What that left to
the badge at its players' place: a mean 10 to 53% of a piled player's icon
under one, by the fight and the size, and 0 to 31% of those icons wholly under
one (none at 4 times). And to the crowd: 6 to 8%, 13 to 25% and 25 to 44% of
the icons at 1, 2 and 4 times over three quarters covered by nearer icons
(with the lift 9 to 13%, 18 to 29% and 33 to 51%); the crowd is as it was.

So the badge keeps off the icons, where that is near
(positions_canvas.layout). It hangs under its own players' icons: straight
down from their place until its top is a pixel under the foot of the lowest of
their icons (_under). An icon's foot is ICON_GAP_PX past the body over its
player's place, so a badge hung this far still holds its players' place, and
has no line to it, unless one of them stands a body's radius and that gap
lower on the screen than their middle (most badges have a line all the same,
in both views, for the marks they keep off: the figures are below). And where
a badge has to move aside, off a mark, a boss, another badge, a note or the
view's buttons, it is first sent where those alone send it, as it always was
and as strictly (_avoid). Then the players' icons are weighed (_avoid's
*soft*): among that spot and the spots beside a mark or an icon that lie at
most positions_canvas.BADGE_REACH_PX (40 px at 100% text) further from where
the badge hung, it takes the one that covers least of the marks, so never more
than that first spot, and of those the one with the least way to go and the
least icon under it, a whole icon under the badge counted as
BADGE_ICON_WAY_PX (85) pixels of way and a part of one by its share. So it
steps off an icon that is well into it where a short step does it, stays on
the corner of one, lies on an icon before it lies on a mark, and does not go
far for an icon: where clearing one is past its reach, it is drawn over it.
Seen from above, where a piled player has no icon, a badge is placed as it
always was, but for the whole pixels it stands on in both views (_put).

The reach is there for the leaps. The rule was first built without one, an
icon weighed by its square pixels (12 to a pixel of way), and a badge then
crossed the group to clear an icon, and back when the icons had moved a
little. Measured over the same three fights whole (16,314 moments 50 ms apart
as played, the canvas 627 x 711, the view fitted, the icons at 1, 2 and 4
times), a leap being a badge that went that much further in one step than its
players' place did. With the badge at its place and the view fitted by its
box's corners (both fits are below) a badge leapt over 100 px 13.3 times a
minute, over 150 px 1.2 times, and 225 px at the longest. With the view fitted
to the places and no rule for the icons: 14.3 times, 1.2 times and 210 px.
With that first rule, at the three sizes: over 100 px 14.8, 24.3 and 35.9
times a minute, over 150 px 1.0, 2.8 and 10.4 times, and 213, 296 and 296 px.
It grew with the icons because a larger icon weighed more; weighed by its
share an icon weighs the same at every size. So weighed, and with a reach of
16, 24, 32 and 40 px and with none, a badge leapt over 100 px 11.6, 12.5 and
10.8 times a minute at the three sizes (16 px); 13.2, 14.1 and 11.9 (24);
14.1, 16.0 and 14.1 (32); 15.7, 19.8 and 17.7 (40); 21.7, 23.9 and 24.6
(none). The reach is 40 px: set for the icons' sake, a choice with its price.
The price is the leaps, and a little more way and line (below). 24 px is the
furthest of the five at which a badge leaps over 100 px no more often than
with no rule for the icons at all, at each size; at 40 px it leaps so more
often at each, 15.7, 19.8 and 17.7 times a minute against 14.3, over 150 px
1.2, 1.0 and 1.9 times against 1.2, and 237, 197 and 189 px at the longest
against 210 (at 24 px 0.9, 0.6 and 1.2 times, and 186, 185 and 182 px). More
of them come in pairs, there and mostly back: of the leaps over 100 px in the
13.6 minutes 60, 82 and 81 followed another of the same badge within a second
(41, 43 and 39 at 24 px; 51 with no rule). What it buys is the icons: the squares of a
badge's own players under it, in squares a moment at the three sizes, were
0.24, 0.23 and 0.15 (16 px); 0.17, 0.17 and 0.12 (24); 0.14, 0.13 and 0.09
(32); 0.10, 0.08 and 0.06 (40); 0.03, 0.03 and 0.02 (none); and other players'
0.23, 0.31 and 0.29; 0.13, 0.24 and 0.25; 0.10, 0.16 and 0.20; 0.08, 0.10 and
0.17; 0.03, 0.05 and 0.09. The weight, 85 px, is what a whole icon at 2 times
weighed under the first rule (32 x 32 px at 12 to the pixel). It moves little
beside the reach: at 40, 85 and 170 px, with the reach of 40 px, a badge leapt
over 100 px 14.7, 17.1 and 15.4 times a minute at the three sizes; 15.7, 19.8
and 17.7; 16.0, 20.1 and 19.1; and other players' squares under badges were
0.09, 0.13 and 0.20; 0.08, 0.10 and 0.17; 0.08, 0.10 and 0.15.

What it gains, the same fights measured the same way, the icons at 2 and 4
times: the icons' squares under badges, counted in squares a moment. Of the
badge's own players: 0.68 and 0.55 with the badge at its place and the view
fitted by its box's corners, 0.48 and 0.33 with the badge there and the view
fitted to the places, and 0.08 and 0.06 now. Of other players: 0.61 and 0.55,
0.47 and 0.43, and 0.10 and 0.17 now (seen from above 0.21 and 0.18). In the
finished picture, pixel by pixel, with the fit and the badge's rule together:
a mean 0.23 and 0.19 of an icon's square was under a badge, a mark or a name,
and 0.071 and 0.065 is; the icon showed more strongly than any other on 0.61
and 0.51 of its square, and does on 0.755 and 0.619; and of the seven icons
4.0 and 3.0 a moment had 60% of their square to themselves, and 5.1 and 3.95
have. What is left is the crowd's own: 0.17 and 0.32 of an icon's square is
under another icon (0.16 and 0.30 before, and with a reach of 24 px: the icons
stand where they stood with that, and what a badge no longer covers of an icon
that lies under another is counted here).

What it costs is the badge's way from its players' place: a mean 36 px before
(32 seen from above, 33 with the fit and no rule for the icons), and 41 and 39
px now (38 and 37 with a reach of 24 px), at most 147 px before and 156 and
154 now; 73% of the badges did not hold their players' place before (70% seen
from above), and 73% and 71% now; the line of a moved badge crossed a mark in
5.1% of the badges before and does in 7.0% and 7.9% (5.8% and 6.3% with a
reach of 24 px). No badge is kept off the adds, as before: one lay on some of
an add's mark 6,206 and 6,422 times in the 16,314 moments (6,154 and 6,247
with a reach of 24 px). And the leaps over 20 px: a badge went that much further
than its players moved 104 times a minute before, 98 with the fit and no rule
for the icons, and 102 and 103 now (75 seen from above): the rule for the
icons is about 5 of them a minute. A number in a badge leapt so 877 times a
minute before, and 808 and 800 times now (530 seen from above). That fall is
the fit's, which leaves fewer players in a badge, and not the rule's: by
another count of the same leaps, with the fit in both, 802 times a minute with
no rule for the icons and 830 and 823 with it, and of those between a player's
own mark and a badge 249, and 261 and 254. A badge lay on a player's mark in
0.18% of the badges before, where the canvas had no room, and in 0.05% and
0.06% now (0.12% seen from above).

The three fights together hide what one of them does. A badge's leaps over 20
px a minute, before and now at 2 times: Lokkestiiz 104 and 97, Nahviintaas
104 and 93, and Yolnahkriin, where the group stands closest, 104 and 127. That
is the fit's doing and not the icons': with the fit and no rule for them 90,
88 and 128 (seen from above 85, 45 and 114). Over 100 px the rule for the
icons adds to each: Lokkestiiz 12.9 before and 21.1 now, Yolnahkriin 18.3 and
28.2, Nahviintaas 10.9 and 14.0 (with the fit and no rule 13.1, 22.3 and 10.7;
with a reach of 24 px 15.7, 21.7 and 8.5). And a number in a badge, over 20
px, before and now at 2 and 4 times: Lokkestiiz 970, and 831 and 837;
Yolnahkriin 994, and 1,110 and 1,088; Nahviintaas 737, and 621 and 610.

All of that is of the badge as it was until issue #556, 32 px high with one
row of players and 56 with two. With the role's icon over the number and the
line of the damage shield (positions_canvas has them) it is 40 and 72 px high,
and goes aside a little more. Over the same three fights, the old badge and
the new one counted in one way, the icons at 2 and 4 times: a badge leapt over
100 px 19.3 and 17.1 times a minute and does 22.4 and 21.3 times (seen from
above 9.3 and 12.5); its way from its players' place was a mean 40.7 and 39.3
px and is 45.4 and 44.7; badges covered 0.78% of the picture and cover 0.99%
(0.53% and 0.66%), and of a player's icon a mean 2.63 and 3.27% and now 2.59
and 3.49%. At 200% text, the icons at 4 times, 61.7 leaps a minute are 68.3.
Cells 18 px wide in the place of 20 leapt 19.1 and 19.5 times a minute; that
was not taken, for a shorter bar of health and icons nearer one another than
in the picture the maintainer chose.

A moved badge's line and dot go under the marks. Seen from above each badge
paints its dashed line, and the dot at its players' place, with itself: over
the marks and over the badges before it. Here the groups stand closer on the
screen, and with the icons at 2 times one badge's dot lay where a number of
another badge is in 7.6% of Yolnahkriin's moments, and in 0.9% and 2.4% of
Lokkestiiz's and Nahviintaas's (seen from above 3.1%, 0.5% and 0.6%); its line
crossed one in 6.5%, 1.3% and 2.7% (3.1%, 1.1% and 0.4%), and the number of a
player drawn alone in 7.4%, 3.6% and 3.7% (5.3%, 4.1% and 1.7%). So in this
view every moved badge's line and dot are painted before the marks and the
badges (positions_canvas._paint_pile_line): they lie where they lay, and no
number is under one.

A badge's box is painted over them too, and painted there alone the tie was
lost under it. Pixel by pixel, a moment every 500 ms of the three fights,
1,715 moved badges at 2 times and 1,655 at 4: the line ran under another
badge's box in 13.5% and 14.0% of them, the dot was over half hidden in 13.1%
and 14.3%, and under 6 px of line and dot together could be seen in 89 and 93
of them, 5.2% and 5.6% (at 2 times 11 of Lokkestiiz's 550, 40 of Yolnahkriin's
519 and 38 of Nahviintaas's 646). A dot at the edge of another badge, its line
gone under that badge, read as that badge's own. So what reaches into a
badge's box is painted once more on the box, cut to it, before the box's own
players (positions_canvas._lines_across): the other badges' lines and
dots, and a badge's own dot where its players' place is a pixel or two outside
it. Now under 6 px of the tie is seen in 3 and 2 of the moved badges (0.17%
and 0.12%: at 2 times 1, 2 and none), the dot is over half hidden in 5.4% and
5.6%, and of the 1,416 lines of 6 px or more at 2 times under 6 px was seen of
119 and is of 13 (at 4 times of 9 of 1,323); 87% of such a line is seen at the
mean, 80% before. What stays hidden lies under a mark or the bar of its
health, which is the point. The second pass costs a mean 0.01 ms of a repaint:
0.04 ms in the fifth of the moments that have such a box (23 and 24 of 108, at
most 0.18 ms), and nothing in the others.

The fit. Seen from above the view is fitted to a box: the middle 96% of the
players' and bosses' places over the fight along each of the map's two axes,
padded (positions_canvas.box_of). The box, the boxes of the view that follows
and the piles are worked out as before, in the map's own axes and in pixels,
and seen from above the view fitted to them is what it was, term for term
(fit). This
view was first fitted to the bounds of that box's four corners on the screen
(corner_bounds). That holds everything in the box and a good deal more: a box
upright on the map is a diamond on the screen, its far corners are places
nobody stands at, and a square box needs 1.41 times its side across. So the
group was drawn smaller here than seen from above, in the view whose icons
need the most room. Measured on three boss fights of a real Sunspire log (12
players, 16,314 moments 50 ms apart as played, the canvas 627 x 711, the view
fitted): the ground was drawn at 9,447 px to a map's side against 12,831 seen
from above, a player's nearest other player was a mean 22 px away against 42,
and 5.6 of the 12 players were in a pile's badge against 3.1.

It is now fitted to where the group stands along the screen's own two axes
(bounds_of): the same trimming, positions_canvas.FIT_LOW to FIT_HIGH, of the
places across the screen (x - y) and up and down it (x + y, drawn half as
high), padded by positions_canvas.TILT_PAD of the longer side as it lies on
the ground, half as much up and down as across, since a step up the screen is
drawn half as long as the same step across. fit_bounds holds those bounds
whole and in the middle of the canvas, at the largest scale that does. Nothing
is moved down to make room for the icons: their room over the group is the
pad's. The bounds go wherever the box goes, as a field beside it (Fit): the
fitted view's, and a moment's in the view that follows the group, eased and
stepped edge by edge with its box (positions_trails.FollowView). They are not
hung on the box's own tuple: a tuple made again from a box's four numbers, as
the view that follows makes one at every step, would have dropped them without
a word, and the view would have gone back to the corners. A box that comes
with no bounds (a scene made with a box alone) is fitted by its corners.

The pad is 0.2 and not the box's 0.12 by one measure: how often a player is
out of the fitted picture, pinned to its edge with an arrow. The trimming
leaves one place in fifty outside at each end of each axis and the pad brings
most of them back in. Seen from above a player was pinned in 1.35% of the moments of
the three fights (none on Lokkestiiz, 5.5% on Yolnahkriin, 0.1% on
Nahviintaas); fitted by the corners, in none. Fitted to the places with a pad
of 0.12, 0.16, 0.17, 0.18, 0.19 and 0.2: in 4.4%, 2.3%, 0.8%, 0.2%, 0.06% and
none, and on Nahviintaas alone in 9.6%, 5.4%, 1.9%, 0.4%, 0.14% and none
(Yolnahkriin none at any of them, Lokkestiiz 1.0% at 0.12 and none above). 0.2
is the least pad tried at which no fight has a player pinned more often than
seen from above. With it the ground is drawn at 12,327 px to a map's side
(9,447 by the corners, 12,831 seen from above), a player's nearest other
player is a mean 29 px away (22, 42) and 4.6 players are in a badge (5.6,
3.1). A boss is out of the picture in 39% of the moments (33% by the corners,
43% seen from above), and the fights differ: on Lokkestiiz in 49% (33% by the
corners, 58% seen from above), on Yolnahkriin in 2% (1%, 3%) and on
Nahviintaas in 53% (52%, 53%). The pad was chosen by the players, on this
canvas. On a wide canvas the view from above gains more than this one, and a
boss is out more often here than there: on Lokkestiiz in 58% of the moments
against 50% at 900 x 500 and against 45% at 1400 x 700 (a moment every 200 ms;
Yolnahkriin 2% against 2% and 1%, Nahviintaas 53% against 52% at both). A
player is pinned no more often here than seen from above on any of the three
fights at any of six sizes from 420 x 700 to 1407 x 1123: at most in 1.0% of
the moments, on Nahviintaas at the two wide ones, against 3.6%. The padded
bounds fill the canvas one way at least. A group in a line up the screen has
no width of its own, only the pad's, 0.57 of its padded height: on a canvas
narrower than that the pad is what fills the width (seen from above the same,
from 0.19).

Other fights do not all agree. The same pad on 27 more boss fights of four
other logs (Lucent Citadel, Sanity's Edge, Kyne's Aegis and Ossein Cage; a
moment every 250 ms, the same canvas): a player was pinned in fewer moments
here than seen from above in 22 of them, in as many in 2, and in more in 3,
one pull of Ruinach, 7.4% against 0.7%, and two of Exarchanic Yaseyla, 2.1%
against 1.0% and 3.2% against 1.3%. By the log, seen from above and here:
23.0% and 19.2%, 1.2% and 2.7%, 29.5% and 18.4%, 16.0% and 13.0%. And in a
fight the view follows, Jone's Gale-Claw of the Sunspire log: in 6.0% of the
moments seen from above, in 1.9% here, and in none by the corners.

Two things at the canvas's edges come with this fit, which brings the
outermost of the group nearer to them than the corners did. A big icon is kept
whole inside the canvas (positions_canvas._icon_of), so beside the canvas's
side it stands off the middle of its mark, and slides as its player walks
there: at 4 times an icon's middle was at most 52.6 px from its player's place
against 51.5 px by the corners (51 px is where it stands), and slid at most
2.1 px in a step of 50 ms; at 2 times not at all. It is a slide and no leap,
the same rule in both views, and is left as it is. And a boss's name: a name
takes the first side of its unit where it covers nothing
(positions_canvas._place), and the unit itself was never counted, since a box
beside it is clear of it. But a side the canvas's edge pushes back in lies on
the unit, and passed for free: fitted to the places, a boss's name lay on the
boss's own mark in 4.6% of the names of the three fights (10.2% on Lokkestiiz)
against 1.3% by the corners. In this view the unit is counted now and such a
side is passed over: no name lies on its own boss in the three fights. Seen
from above the names are placed as they were, this too: 6.5% of them lie on
their own boss there (15.9% on Lokkestiiz, none on Yolnahkriin, 2.6% on
Nahviintaas).

The zoom, the drag and the switch. The wheel and the drag go through the
inverse (map_of, offset): the place under the pointer stays under it. The
canvas keeps the reader's view as a zoom, the scale that many times the fitted
one, and a shift, the way on the map from the fit's own middle (the box's
centre seen from above, middle_of the bounds here) to the place in the middle
of the canvas. The two fits no longer share a middle (when both had the box's
centre for theirs, the shift was kept as it stood at a switch, and that held
the place in the canvas's middle), so a switch between the views does one of
three things with the shift (positions_canvas.set_isometric); the zoom's
factor is kept in each.

A view the reader has moved keeps the place in the middle of the canvas: the
shift moves by the way between the two middles. The fitted view becomes the
other view's fitted one. Fitted is a zoom of 1 and a shift under
positions_canvas.SHIFT_NONE, which the other view has as none at all: it was
at first a shift of exactly nothing, and that missed a view zoomed in and out
with the wheel at the pointer, which leaves about 1e-17 of the map in the
shift and was 36 px off the fitted picture after the switch on the Gale-Claw
fight.

A view only zoomed, with the buttons, stands on its fit's middle, and wants
two things of the switch: the place in the middle of the canvas, like any
view, and the fitted picture when it is zoomed out again, since the reader
never moved it. Three rules were built. As a moved view's, its shift changed
by the way between the middles and kept: the place stayed, and zoomed out
again the view was 33, 11 and 40 px off the fitted picture on the three
fights. Taken to the other fit's middle instead: zoomed out it was the fitted
picture, but at the switch the place in the canvas's middle went by those 33,
11 and 40 px times the zoom, 74, 24 and 89 px at two presses of + (2.25
times) and 251, 82 and 302 px at five (7.6 times; half the canvas is 313 px).
Now the place is kept, and the shift that keeps it is held as the switch's
own and no move of the reader's (positions_canvas.zoom_by): a zoom that lands
on 1 with that shift still in place drops it. On the three fights, a moment
every 3 s, at two to five presses of +: the place in the middle is 0.0 px off
after the switch at every zoom, and one, three and five presses of +, the
switch and as many of - end on the fitted picture, with no shift at all. A
drag, or a zoom at the pointer, after the switch makes the shift the
reader's; Fit forgets it. What is in the picture still changes with the
view, which shows other ground round the same place: of the players in the
picture before the switch 4%, none and 2% were out of it after at 2.25 times
and 30%, 35% and 11% at 7.6 times (taken to the other middle 5%, 1% and 3%,
and 22%, 40% and 19%).

And where the fit is the moment's own, in the view that follows the group
(positions_canvas.Scene.moving), the shift is left as it stands. There it is
the way from the group's middle as the view has it, and the way between the
two fits' middles is another at every moment: carried over at one moment it
stayed in the shift, and the group left the picture as the fight played. On
the Gale-Claw fight (the canvas 320 x 641, zoomed 2.25 times, Isometric view
ticked at one moment and unticked at a later one, 21 pairs of moments) the
view from above was over 20 px off the one never switched in 14 of the pairs,
by up to 256 px, with 11 of the 12 players out of the canvas; it is the same
picture now in all 21. What the switch itself does there is move the place in
the canvas's middle by the way between the two middles of that moment, once.
That is the price: on that fight (627 x 711, a moment every 3 s, the view
zoomed with the buttons) by up to 82 px at 2.25 times, 122 px at 3.4, 184 px
at 5.1 and 275 px at 7.6, and of the players in the picture before the switch
14%, 18%, 25% and 25% were out of it after (6%, 15%, 6% and 25% when the shift
was carried over, the rule that lost the group as the fight played).

Switched back with nothing moved in between and the same fit, the shift is the
very one it was, to the last digit, so the view from above is the picture it
was. The part of the map the
canvas shows is a slanted rectangle (quad). Its bounds in the map's axes
(map_bounds) are what the trails' chunks and the walls' pieces are left out
by. They hold more than is shown, so what the words say is in the picture, the
walls and the addons' markers, is asked along the screen's own axes instead
(positions_walls.Walls.in_view, positions_markers.Shown.in_view); the small
map marks the slanted shape itself. All of them read the projection, whatever
it was fitted to.

What it costs: up to about 3 ms a repaint, and at a pixel ratio of 2 often
nothing. Measured offscreen, the whole canvas painted flat and tilted in turn,
medians. A made-up moment (12 players with icons at 4 times, 10 adds) on the
grey map and walls of three rooms of two of the shipped maps, 60 rounds, four
times over: at 1000 x 760 and device pixel ratio 1, 2.8 to 5.3 ms flat and 0.8
to 2.6 ms more tilted; at 1407 x 1123 and ratio 2, 7.9 to 14.2 ms flat, and
tilted from 0.4 ms less to 3.0 ms more. The same with a boss on the map of
a Dreadsail Reef boss room (three rounds of 200 and of 80): 3.2 ms flat and
3.9 to 4.0 ms tilted at ratio 1, and 12.2 to 13.3 ms flat and 11.5 to 12.3 ms
tilted at ratio 2. With 70 more adds on it (93 marks), 5.7 and 7.8 ms at
ratio 1 and 17.3 and 16.9 ms at ratio 2: the path of the canvas less the
marks' gaps takes 2.3 to 2.6 ms to work out there, and the flat view's second
pass over the ground is saved. On three boss fights of a real Sunspire log
(12 players, seven icons at 4 times, 1000 x 760, four rounds of 50, twice):
2.3 to 2.8 ms flat and 2.7 to 4.1 ms tilted at ratio 1, and 4.4 to 5.6 ms flat
and 4.3 to 6.7 ms tilted at ratio 2. With every player's trail of the whole
fight drawn there at ratio 1, 5.1 to 12.3 ms flat and 5.4 to 10.0 ms tilted: a
trail costs the same on the tilted ground. The fit to the places and the badge
that keeps off the icons came later and cost about half a millisecond of the
tilted repaint: on the same three fights (627 x 711, ratio 1, seven icons at 2
and 4 times, 12 moments of each fight, the median of 15 repaints, both timed
side by side, in six runs) 3.1 to 3.9 ms against 2.6 to 3.3 ms before them,
1.12 to 1.24 times as long in a run. The last two of the six had the lines
painted once more on the badges' boxes and the lighter _avoid below, 1.17 to
1.20 times; timed in turn with the tree before those two, three rounds each,
a repaint took 3.04 to 3.16 ms with them and 3.05 to 3.13 ms without. The
layout is the smaller part of that. Timed as a repaint has it, once, and its
result handed on to the icons' squares (the median of 40 timings at each of
those moments at 2 times, three runs of the tree before the fit and six of
this one): 0.32 to 0.34 ms and 0.05 ms for the squares, against 0.19 to 0.20
ms and 0.07 ms before, so 0.11 to 0.13 ms more. The icons' squares
are worked out once more, for the badges to keep off, and each badge that has
to move tries the spots beside the icons it covers as well. (The layout took
0.36 to 0.38 ms until _avoid kept what each spot covers and its way for the
second choice, and intersected two boxes once and not twice: the same badge
in every one of the 20,184 of four fights' moments, seen from above and here
at three sizes of the icons, and 38 pictures of both views the same to the
byte.) The harness's own figure for the two, 0.73 to 0.83 ms against 0.47 to
0.49 ms, asks for the squares with no layout to go by, and so times the
layout twice. The rest is the picture's and not the rule's: fitted to the
places, 13.2 marks are painted on their own in a repaint of those moments
against 11.7; and it is the runs' own spread, which is as wide as the
difference. All of that was timed with a reach of 24 px. What 40 px adds is
too little to time: the two in turn at each of those moments (the median of 40
timings, three rounds at 2 times and three at 4), a repaint took 3.3 to 3.7 ms
with 40 px and 3.2 to 3.7 ms with 24, and a moment's layout a median 0.002 to
0.006 ms more.

Four things keep it there. The grey map is tilted once for a map and theme
and kept (positions_shade): turned at each paint it took 12.8 to 13.1 ms at
1407 x 1123 and ratio 2, kept 5.2 to 5.3 ms, as the flat view's own. The walls
keep off the marks by a clip on their own stroke (the canvas less the gaps),
1.6 to 2.5 ms at 1000 x 760 and ratio 1: painting the ground and the grid
again under the gaps, as the flat view does in 0.6 to 0.7 ms, took 14 to 17 ms
there, 13 of them the grid's slanted lines under the gaps' clip (at ratio 2
the two ways took the same, 3 to 4 ms). The grid's lines are not smoothed
(positions_canvas._paint_tilted_grid): smoothed they took 2.6 to 7.2 ms of a
repaint at 1407 x 1123 and ratio 2, plain 0.5 to 1.1 ms, and the whole tilted
repaint 2.2 to 7.7 ms more than the flat one. And the pens stay cosmetic, as
wide on the screen as they say, where a plain pen through the tilt is squeezed
with the ground, to half its width up the screen.
"""

from __future__ import annotations

import math
from typing import NamedTuple

# The settings' key of Show's Isometric view
CONFIG_KEY = "positions.isometric"

# cos 45 degrees
C = math.sqrt(0.5)
# The tilt: screen = LINEAR x map, rows first (see the module)
LINEAR = ((C, -C), (C / 2, C / 2))


def turned(dx: float, dy: float) -> tuple[float, float]:
    """A direction on the map as it points on the tilted screen: through
    LINEAR, one long; (0, 0) stays."""
    x, y = (dx - dy) * C, (dx + dy) * (C / 2)
    long = math.hypot(x, y)
    return (x / long, y / long) if long > 0 else (0.0, 0.0)


class Projection(NamedTuple):
    """Map shares to a widget's pixels: *scale* pixels to a map's side along
    the ground, the map's (0, 0) at (*ox*, *oy*), flat (seen from above, the
    canvas's transform as it always was) or *tilted* (see the module). Flat,
    every method is the canvas's old arithmetic, term for term."""
    scale: float
    ox: float
    oy: float
    tilted: bool = False

    def point(self, x: float, y: float) -> tuple[float, float]:
        """Where the map's (*x*, *y*) is drawn."""
        if not self.tilted:
            return self.ox + x * self.scale, self.oy + y * self.scale
        return (self.ox + (x - y) * C * self.scale,
                self.oy + (x + y) * (C / 2) * self.scale)

    def map_of(self, sx: float, sy: float) -> tuple[float, float]:
        """The place on the map drawn at the pixel (*sx*, *sy*)."""
        return self._back((sx - self.ox) / self.scale, (sy - self.oy) / self.scale)

    def offset(self, dx: float, dy: float) -> tuple[float, float]:
        """A move of (*dx*, *dy*) pixels as a move on the map."""
        return self._back(dx / self.scale, dy / self.scale)

    def _back(self, u: float, v: float) -> tuple[float, float]:
        if not self.tilted:
            return u, v
        return C * u + 2 * C * v, 2 * C * v - C * u

    def direction(self, dx: float, dy: float) -> tuple[float, float]:
        """A direction on the map as it points on the screen: itself flat,
        turned and one long when tilted."""
        return turned(dx, dy) if self.tilted else (dx, dy)

    def bounds(self, box) -> tuple[float, float, float, float]:
        """(left, right, top, bottom) on the screen of a box of the map (x0,
        x1, y0, y1): of its four corners."""
        x0, x1, y0, y1 = box
        if not self.tilted:
            (left, top), (right, bottom) = self.point(x0, y0), self.point(x1, y1)
            return left, right, top, bottom
        xs, ys = zip(*(self.point(x, y) for x in (x0, x1) for y in (y0, y1)))
        return min(xs), max(xs), min(ys), max(ys)

    def quad(self, width: float, height: float) -> tuple:
        """The four corners, on the map, of a widget *width* by *height*:
        its top left, top right, bottom right and bottom left. Tilted, a
        slanted rectangle."""
        return (self.map_of(0, 0), self.map_of(width, 0), self.map_of(width, height),
                self.map_of(0, height))

    def map_bounds(self, width: float, height: float) -> tuple[float, float, float, float]:
        """The box of the map (x0, x1, y0, y1) a widget *width* by *height*
        shows: tilted, the bounds of its quad, which hold more than it
        shows."""
        if not self.tilted:
            scale, ox, oy = self.scale, self.ox, self.oy
            return (-ox / scale, (width - ox) / scale, -oy / scale, (height - oy) / scale)
        xs, ys = zip(*self.quad(width, height))
        return min(xs), max(xs), min(ys), max(ys)

    def matrix(self) -> tuple[float, float, float, float, float, float]:
        """The six numbers of the QTransform that draws map shares here:
        m11, m12, m21, m22, dx, dy."""
        scale = self.scale
        if not self.tilted:
            return scale, 0.0, 0.0, scale, self.ox, self.oy
        return (LINEAR[0][0] * scale, LINEAR[1][0] * scale, LINEAR[0][1] * scale,
                LINEAR[1][1] * scale, self.ox, self.oy)


class Fit(NamedTuple):
    """What a view is fitted to, of one map frame or of one moment of the
    view that follows the group: *box*, the box of the map (x0, x1, y0, y1)
    the view from above fits, and *bounds*, where the same places stand along
    the tilted screen's two axes (bounds_of), which the isometric view fits.
    *bounds* is None for a box that came with no places: the isometric view
    then fits the box's four corners (corner_bounds)."""
    box: tuple
    bounds: tuple | None = None


def unit(x: float, y: float) -> tuple[float, float]:
    """A place of the map on the tilted screen at a scale of 1, the map's
    (0, 0) at the screen's: (across, down)."""
    return (x - y) * C, (x + y) * (C / 2)


def corner_bounds(box) -> tuple[float, float, float, float]:
    """(left, right, top, bottom) on the tilted screen at a scale of 1 of a
    box of the map (x0, x1, y0, y1): of its four corners, so they hold every
    place in the box. A square box is a diamond there, 1.41 times its side
    across, and its corners are its far points."""
    return Projection(1.0, 0.0, 0.0, True).bounds(box)


def bounds_of(xs, ys, low: float, high: float, pad: float, least: float) -> tuple:
    """(left, right, top, bottom) on the tilted screen at a scale of 1 of
    where the places (*xs*, *ys*) stand: their *low* to *high* percentiles
    along each of the screen's two axes (across, x - y; down, x + y, half as
    high), padded by *pad* of the longer side and never narrower than
    *least*, as the view from above trims and pads its box along the map's
    axes (positions_canvas.box_of). The sides are measured on the ground: a
    step across the screen is as long as it is drawn and a step up it twice
    as long, so the pad and the least side are halved up and down."""
    us = sorted((x - y) * C for x, y in zip(xs, ys))
    vs = sorted((x + y) * (C / 2) for x, y in zip(xs, ys))

    def share(values, q):
        return values[int(q * (len(values) - 1))]
    u0, u1 = share(us, low), share(us, high)
    v0, v1 = share(vs, low), share(vs, high)
    side = max(u1 - u0, 2 * (v1 - v0), least)
    edge = pad * side
    cu, cv = (u0 + u1) / 2, (v0 + v1) / 2
    half_u, half_v = max(u1 - u0, least) / 2 + edge, max(v1 - v0, least / 2) / 2 + edge / 2
    return (cu - half_u, cu + half_u, cv - half_v, cv + half_v)


def fit(box, width: float, height: float, margin: float) -> Projection:
    """The flat Projection that fits a box of the map (x0, x1, y0, y1) in
    the middle of a widget *width* by *height*, *margin* kept free on every
    side, at one scale: the view from above, the canvas's transform as it
    always was."""
    x0, x1, y0, y1 = box
    wide, high = max(1e-9, x1 - x0), max(1e-9, y1 - y0)
    room_w = max(1.0, width - 2 * margin)
    room_h = max(1.0, height - 2 * margin)
    scale = min(room_w / wide, room_h / high)
    ox = margin + (room_w - wide * scale) / 2 - x0 * scale
    oy = margin + (room_h - high * scale) / 2 - y0 * scale
    return Projection(scale, ox, oy)


def middle_of(bounds) -> tuple[float, float]:
    """The place of the map in the middle of *bounds* (left, right, top,
    bottom, on the tilted screen at a scale of 1)."""
    left, right, top, bottom = bounds
    return Projection(1.0, 0.0, 0.0, True).map_of((left + right) / 2, (top + bottom) / 2)


def fit_bounds(bounds, width: float, height: float, margin: float, zoom: float = 1.0,
               shift=(0.0, 0.0)) -> Projection:
    """The tilted Projection that fits *bounds* (left, right, top, bottom,
    on the tilted screen at a scale of 1: bounds_of, or corner_bounds) in the
    middle of a widget *width* by *height*, *margin* kept free on every
    side, at one scale. *zoom* and *shift* are the reader's view, as the
    canvas keeps it: the scale that many times the fitted one, and the place
    in the middle of the widget that far, on the map, from the bounds' own
    middle (middle_of)."""
    left, right, top, bottom = bounds
    wide, high = max(1e-9, right - left), max(1e-9, bottom - top)
    room_w = max(1.0, width - 2 * margin)
    room_h = max(1.0, height - 2 * margin)
    scale = min(room_w / wide, room_h / high) * zoom
    mx, my = middle_of(bounds)
    u, v = unit(mx + shift[0], my + shift[1])
    return Projection(scale, margin + room_w / 2 - u * scale, margin + room_h / 2 - v * scale, True)
