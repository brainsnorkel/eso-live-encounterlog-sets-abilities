"""
Design: The bars against the cap. The Pen and crit tab listed every source
of penetration and critical damage with its value and its uptime, and left
the adding up to the reader: how far each one went, what was still missing,
and how much of it all was past the cap when it landed (issue #367). So each
of the tab's two sections begins with one stacked bar, from zero to the
player's average (or to the cap, when the average is short of it), with the
cap drawn across it.

What the lengths are. A segment is as long as what that source gave on
average over this player's damage, so the segments end at the average
(pen_crit._source_average has the arithmetic, and why the share of damage is
not the uptime in the table). The player's own part is one segment: the
table under the bar lists what is in it, and split by passive, set and star
most of its pieces were too thin to name.

Short and over at once. Debuffs come and go, so a player can be past the cap
for most of their damage and short of it for the rest. In 165 of 262
readings of a player against a boss, in three veteran trial logs, the
penetration was both short of its cap and over it by half a percent of the
cap or more, and the critical damage in 80. One mark at the cap would tell
such a player that all is well. So the bar has a mark of its own at the
effective figure, each second capped, and the two differences in words
beside it: up to the cap is what was short, up to the average is what went
over when it landed. The second stretch is hatched. The hatching says how
much was over, not whose it was: the log does not say which source was the
one too many, so it covers whatever lies at the end of the bar.

Why the own part is at the end. It is what this player can trade for
something else, where the debuffs are there for everybody. Over 315 damage
dealers who were over the cap, in 64 veteran trial boss fights, it was 4,228
penetration (medians), and the effective figure would have been 1,242 less
without it. At the start of the bar all of it was drawn solid; at the end,
714 is. The price: a small own part can be hatched from end to end.

One picture, cut up. Qt's rich text draws neither a line across table cells
nor a hatch, so the bar is a picture. A picture has one link and one hover,
and each source needs its own. So it is drawn once and cut into upright
slices, one for each segment and one for the space after them, which the
page puts side by side: each slice is in a link of its own, so the pointer
and Tab reach a source as they reach an icon on a bar, and its alt text
gives a screen reader its name and its average. The rest of its hover is in
the row under the bar, where a listener would hear every caster again. The
cuts are on multiples of CUT_PX logical pixels, which is a whole number of
device pixels at every quarter step of display scaling, so the slices meet
without a seam; a segment too thin to point at has a slice of at least
LEAST_SLICE_PX, whose room comes from both sides of it (CapBar._cut).

Colours. One hue for each group of rows in the table under the bar, not one
for each source: there are up to eight sources, and the table's order and
headings already name them. The hues hold at least 10 (CIEDE2000) apart
under the three colour-vision deficiencies in either theme, and each
segment's name is on it where it fits, so colour is never the only cue
(issue #77). Every fill stands at 3:1 or more against both backgrounds of
its theme, the floor for the app's bars (tests/unit/test_palette.py).

The page asks for a slice by address, ``capbar:<key>/<n>?v=<token>``, and for
a legend's square by ``capbar:swatch/<group>?dark=<0|1>&px=<n>`` (the
hatched one is ``over-<group>``, in the colour the hatching lies on), which
FightView.loadResource answers from the bars the window gave it
(FightView.set_cap_bars). Qt keeps a page's pictures by address, so the
token is made from all that the picture shows.
"""

import hashlib
import html
from math import ceil, floor

from PySide6.QtCore import QPointF, QRectF, Qt, QUrl, QUrlQuery
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
)

from gui.build_render import ASSUMED_MARK, _num
from gui.fight_render import _theme
from gui.name_mask import NO_MASK
from pen_crit import cap_bar, player_totals

BAR_SCHEME = "capbar"
SWATCH = "swatch"
SOURCE_HREF = "esolog:source/"  # + the bar's key and the segment's number
# The fills, by theme (dark?): a group's hue, the stretch still short of the
# cap and its edge
COLOURS = {
    False: {"base": "#6f757b", "own": "#257de0", "buff": "#f25b0f", "debuff": "#009f80",
            "track": "#eceff1", "edge": "#c3c8cd"},
    True: {"base": "#b1b7bd", "own": "#3f7fee", "buff": "#e76624", "debuff": "#00a888",
           "track": "#3a3f45", "edge": "#565c63"},
}
INKS = ("#0b0b0b", "#ffffff")
OVER = "over"  # the legend's hatched square
OVER_TEXT = "Over the cap when it landed"
TEXT_SCALE = 0.92  # the picture's text, of the page's
CUT_PX = 4
LEAST_SLICE_PX = 8
LEAST_WIDTH = 240
MOST_SWATCH_PX = 200
RIGHT_PX = 4  # after a bar that ends at its scale's end: room for the cap's line
GAP_PX = 2  # between two segments
# Shares of a line of text (15 px at 9 pt), so that they grow with it
TICK = 0.27  # the cap's line above and below the bar
MARK = 0.47  # the effective figure's triangle
SPACE = 0.6  # between the triangle and the words beside it
WORDS_GAP = 0.8  # between two of those
# A difference from the cap under this share of it is not worth the words
WORTH_SAYING = 0.005


def _luminance(color: QColor) -> float:
    channels = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                for c in (color.redF(), color.greenF(), color.blueF())]
    return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]


def ink(fill: str) -> str:
    """The text colour that reads better on *fill*."""
    ground = _luminance(QColor(fill))

    def contrast(text: str) -> float:
        low, high = sorted((ground, _luminance(QColor(text))))
        return (high + 0.05) / (low + 0.05)
    return max(INKS, key=contrast)


def _hatch(painter: QPainter, rect: QRectF, step: float, weight: float) -> None:
    """Cut slanted lines out of what is drawn in *rect*: the page shows
    through, whatever its colour."""
    painter.save()
    painter.setClipRect(rect)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setCompositionMode(QPainter.CompositionMode_DestinationOut)
    painter.setPen(QPen(QColor("black"), weight))
    x = rect.left() - rect.height()
    while x < rect.right() + weight:
        painter.drawLine(QPointF(x, rect.bottom()), QPointF(x + rect.height(), rect.top()))
        x += step
    painter.restore()


def fitted(width: int) -> int:
    """The width a bar with *width* px to itself is drawn at."""
    return max(LEAST_WIDTH, int(width) // CUT_PX * CUT_PX)


class CapBar:
    """One section's bar: *key* 'pen' or 'crit', *figures* from
    pen_crit.cap_bar, *width* the logical pixels it may take, *base_pt* the
    page's font size, *on* what the debuffs are on ('boss' or 'enemies') and
    *names* the Hide names mask."""

    def __init__(self, key: str, figures: dict, width: int, dark: bool, base_pt: float,
                 on: str = "", names=None):
        self.key = key
        self.percent = key == "crit"
        self.segments = list(figures["segments"])
        self.cap = float(figures["cap"])
        self.effective = float(figures["effective"])
        self.average = float(figures["average"])
        # The one whose build Own is: the front one, or under Oakensoul Ring
        # the one in use (issue #585)
        self.weapon_bar = str(figures.get("bar") or "front")
        self.dark = bool(dark)
        self.width = fitted(width)
        self.base_pt = float(base_pt)
        self._target = {"boss": "the boss", "enemies": "the enemies"}.get(on, "the target")
        # What a debuff's uptime is a share of (pen_crit.fight_fields, issue #422)
        self._debuff_time = "the time the group was hitting the boss" if on == "boss" else "the fight"
        self._names = names or NO_MASK
        self._scale = (self.width - RIGHT_PX) / max(self.cap, self.average, 1.0)
        self.slices = self._cut()
        self._pictures: dict = {}
        shown = (key, figures, self.width, self.dark, self.base_pt)
        self._token = hashlib.blake2b(repr(shown).encode("utf-8"), digest_size=6).hexdigest()

    # ---- what it says ----

    def _number(self, value) -> str:
        return _num(value, self.percent)

    def _worth_saying(self, value: float) -> bool:
        return value >= self.cap * WORTH_SAYING

    def _is_over(self) -> bool:
        return self._worth_saying(self.average - self.effective)

    def _differences(self) -> str:
        """'1,017 short · 2,916 over the cap when it landed', '' at the cap."""
        short, over = self.cap - self.effective, self.average - self.effective
        return " · ".join(
            ([f"{self._number(short)} short"] if self._worth_saying(short) else [])
            + ([f"{self._number(over)} over the cap when it landed"] if self._is_over() else []))

    def _caster(self, caster: dict) -> str:
        name = self._names.text(str(caster.get("name") or "unknown"))
        via = f" via {caster['via']}" if caster.get("via") else ""
        return f"{name}{via} {int(caster.get('pct') or 0)}%"

    def _words(self, segment: dict) -> tuple[str, str, list[str]]:
        """A segment's name, what it is, and the lines about it, as text."""
        value = self._number(segment["value"])
        average = f"{value} on average over this player's damage"
        if segment.get("each"):
            return segment["name"], f"Champion Point passive ({ASSUMED_MARK})", [
                average, f"{self._number(segment['each'])} × {segment['effects']:.1f} status effects on the target"]
        if segment["group"] in ("base", "own"):
            parts = ", ".join(f"{name}{f' ({ASSUMED_MARK})' if assumed else ''} {self._number(part)}"
                              for name, part, assumed in segment.get("parts") or [])
            build = f"the {self.weapon_bar} bar's build"
            kind = (build if segment["group"] == "own" else
                    f"every character and {build}" if parts else "every character")
            # Own is one bar's figure, counted for every second whichever bar was up
            held = "all fight" if segment["group"] == "base" and not parts else "counted all fight"
            return segment["name"], kind, [f"{value} {held}"] + ([parts] if parts else [])
        of_what = self._debuff_time if segment["group"] == "debuff" else "the fight"
        lines = [average,
                 (f"{self._number(segment.get('full'))} while it was up: "
                  f"{int(segment.get('uptime_pct') or 0)}% of {of_what}, "
                  f"{int(segment.get('damage_pct') or 0)}% of this player's damage")]
        if segment.get("via"):
            lines.append(str(segment["via"]))
        if segment.get("casters"):
            lines.append("From " + ", ".join(self._caster(caster) for caster in segment["casters"]))
        kind = "buff on this player" if segment["group"] == "buff" else f"debuff on {self._target}"
        return segment["name"], kind, lines

    def href(self, index: int) -> str:
        return f"{SOURCE_HREF}{self.key}/{index}"

    def tooltips(self) -> dict[str, str]:
        """Hover text for each segment's link."""
        e = html.escape
        tips = {}
        for index, segment in enumerate(self.segments):
            name, kind, lines = self._words(segment)
            tips[self.href(index)] = "<br>".join([f"<b>{e(name)}</b> · {e(kind)}", *map(e, lines)])
        return tips

    def html(self) -> str:
        """The bar and its legend for the page: the slices side by side, each
        source's in a link with its name and average as alt text, and the
        effective figure against the cap as the last one's."""
        e = html.escape
        out = []
        for number, (_x, _width, index) in enumerate(self.slices):
            if index is None:
                words = [f"Effective {self._number(self.effective)} of {self._number(self.cap)}"]
                alt = ", ".join(words + ([self._differences()] if self._differences() else []))
            else:
                name, kind, lines = self._words(self.segments[index])
                alt = ", ".join([name, kind, lines[0]]) + ";"
            image = f'<img src="{BAR_SCHEME}:{self.key}/{number}?v={self._token}" alt="{e(alt)}">'
            out.append(image if index is None else f'<a href="{self.href(index)}">{image}</a>')
        return (f"<p style='margin:0;white-space:nowrap'>{''.join(out)}</p>"
                f"<p style='margin:0 0 4px 0'>{self._legend()}</p>")

    def _legend(self) -> str:
        """A square and its meaning for each group the bar has, each held
        together so that a narrow page breaks the line between two."""
        base = next((segment["name"] for segment in self.segments if segment["group"] == "base"), "Base")
        labels = {"base": base, "buff": "Buffs on this player", "debuff": f"Group on {self._target}",
                  "own": "Own", OVER: OVER_TEXT}
        groups = {segment["group"] for segment in self.segments} | ({OVER} if self._is_over() else set())
        px = max(6, round(self.base_pt * 1.1))
        small = f"font-size:{self.base_pt * TEXT_SCALE:.2f}pt"
        hatched = f"{OVER}-{self.segments[-1]['group']}" if self.segments else OVER
        items = [f'<img src="{BAR_SCHEME}:{SWATCH}/{hatched if group == OVER else group}'
                 f'?dark={int(self.dark)}&amp;px={px}" alt="">'
                 f"<span style='color:{_theme(self.dark)['muted']};{small}'>&nbsp;"
                 f"{html.escape(label).replace(' ', '&nbsp;')}</span>"
                 for group, label in labels.items() if group in groups]
        return "&nbsp;&nbsp;&nbsp; ".join(items)

    # ---- where it goes ----

    def _cut(self) -> list[tuple[int, int, int | None]]:
        """The slices, left to right, as (x, width, the segment's number or
        None for the space after the last one).

        A thin segment's slice is wider than the segment, so the cuts near it
        are not where the segments meet. With the least width of every slice
        before it taken off, a cut only has to be no less than the one before
        it; halfway between the most of those up to it and the least of those
        from it on is then as near as all of them can be, and a cut with room
        on both sides stays where it was. Pushed along to the right instead,
        three thin debuffs put the first 15 px of Own under the last of
        them."""
        most = self.width - CUT_PX - len(self.segments) * LEAST_SLICE_PX
        free, at = [0], 0.0
        for number, segment in enumerate(self.segments, 1):
            at += segment["value"]
            cut = round(at * self._scale / CUT_PX) * CUT_PX
            free.append(min(max(0, cut - number * LEAST_SLICE_PX), most))
        edges = [round((max(free[:i + 1]) + min(free[i:])) / 2 / CUT_PX) * CUT_PX + i * LEAST_SLICE_PX
                 for i in range(len(free))]
        slices = [(edges[i], edges[i + 1] - edges[i], i) for i in range(len(self.segments))]
        return [*slices, (edges[-1], self.width - edges[-1], None)]

    @staticmethod
    def _font(font: QFont, bold: bool = False) -> QFont:
        """The picture's text in the view's font."""
        own = QFont(font)
        own.setPointSizeF(max(1.0, font.pointSizeF() * TEXT_SCALE))
        own.setBold(bold)
        return own

    def _line(self, font: QFont) -> int:
        return ceil(QFontMetricsF(self._font(font, True)).height())

    def band(self, font: QFont) -> tuple[int, int]:
        """The bar's top and bottom in the picture: a line of text and the
        cap's tick above it."""
        line = self._line(font)
        top = line + self._tick(font)
        return top, top + round(line * 1.4)

    def _tick(self, font: QFont) -> int:
        return round(self._line(font) * TICK)

    def height(self, font: QFont) -> int:
        _top, bottom = self.band(font)
        return ceil((bottom + self._tick(font) + self._line(font) + 2) / CUT_PX) * CUT_PX

    def pointer(self, font: QFont) -> tuple[float, float]:
        """The middle of the foot of the effective figure's triangle, and
        half its width. Its tip is at the figure; at either end of the bar
        the foot moves in, so that all of it is in the picture."""
        half = self._line(font) * MARK * 0.65
        return min(max(half, self.effective * self._scale), self.width - half), half

    def texts(self, font: QFont) -> list[tuple[float, float, str]]:
        """The words under the bar, each (x, width, text): the effective
        figure beside its mark, on the left of it where that fits, and what
        was short and over on the other side, or past the figure."""
        bold = QFontMetricsF(self._font(font, True))
        plain = QFontMetricsF(self._font(font))
        figure, note = f"Effective {self._number(self.effective)}", self._differences()
        a = ceil(bold.horizontalAdvance(figure))
        b = ceil(plain.horizontalAdvance(note)) if note else 0
        mark, _half = self.pointer(font)
        line = self._line(font)
        space, between = round(line * SPACE), round(line * WORDS_GAP)
        left, right = mark - space, mark + space
        if not note:
            return [(left - a if left >= a else right, a, figure)]
        if left >= a and right + b <= self.width:
            return [(left - a, a, figure), (right, b, note)]
        if left >= a + between + b:
            return [(left - a, a, figure), (left - a - between - b, b, note)]
        if right + a + between + b <= self.width:
            return [(right, a, figure), (right + a + between, b, note)]
        # No side has the room: from the left edge, the note cut at the right
        room = floor(max(0.0, self.width - a - between))
        if b > room:
            note = plain.elidedText(note, Qt.ElideRight, room)
            b = min(room, ceil(plain.horizontalAdvance(note)))
        return [(0.0, a, figure), (a + between, b, note)]

    # ---- the picture ----

    def image(self, number: int, font: QFont, dpr: float = 1.0) -> QImage | None:
        """Slice *number* for a view with this *font* at device pixel ratio
        *dpr*; None for a slice there is not."""
        if not 0 <= number < len(self.slices):
            return None
        dpr = max(1.0, float(dpr))
        whole = self.picture(font, dpr)
        x, width, _segment = self.slices[number]
        first, last = round(x * dpr), round((x + width) * dpr)
        part = whole.copy(first, 0, last - first, whole.height())
        part.setDevicePixelRatio(dpr)
        return part

    def picture(self, font: QFont, dpr: float = 1.0) -> QImage:
        """The whole picture, drawn once for a font and a ratio."""
        key = (font.key(), dpr)
        if key not in self._pictures:
            self._pictures[key] = self._draw(font, dpr)
        return self._pictures[key]

    def _draw(self, font: QFont, dpr: float) -> QImage:
        theme, colours = _theme(self.dark), COLOURS[self.dark]
        image = QImage(round(self.width * dpr), round(self.height(font) * dpr),
                       QImage.Format_ARGB32_Premultiplied)
        image.fill(Qt.transparent)
        image.setDevicePixelRatio(dpr)
        painter = QPainter(image)
        painter.setRenderHint(QPainter.TextAntialiasing)
        top, bottom = self.band(font)
        height, tick = bottom - top, self._tick(font)
        mark, end = self.effective * self._scale, self.average * self._scale
        cap_x = self.cap * self._scale
        if self.cap > self.average:
            # What is short of the cap
            painter.fillRect(QRectF(end, top, cap_x - end, height), QColor(colours["edge"]))
            painter.fillRect(QRectF(end + 1, top + 1, max(0.0, cap_x - end - 2), height - 2),
                             QColor(colours["track"]))
        # The segments, with their names where they fit, clear of the hatching
        plain = self._font(font)
        metrics = QFontMetricsF(plain)
        painter.setFont(plain)
        clear = mark if self._is_over() else self.width
        at = 0.0
        for segment in self.segments:
            length = segment["value"] * self._scale
            rect = QRectF(at, top, max(1.0, length - GAP_PX), height)
            at += length
            fill = colours[segment["group"]]
            painter.fillRect(rect, QColor(fill))
            room = min(rect.right(), clear) - rect.left() - 2 * GAP_PX - 6
            for text in (f"{segment['name']} {self._number(segment['value'])}", segment["name"]):
                if metrics.horizontalAdvance(text) <= room:
                    painter.setPen(QColor(ink(fill)))
                    painter.drawText(rect.adjusted(5, 0, 0, 0), Qt.AlignLeft | Qt.AlignVCenter, text)
                    break
        if self._is_over():
            _hatch(painter, QRectF(mark, top, end - mark, height), height / 3.0, height / 10.0)
        # The cap: its figure above, and a line across the bar
        painter.setPen(Qt.NoPen)
        painter.fillRect(QRectF(cap_x - 1, top - tick, 2, height + 2 * tick), QColor(theme["text"]))
        label = f"cap {self._number(self.cap)}"
        wide = ceil(metrics.horizontalAdvance(label))
        painter.setPen(QColor(theme["muted"]))
        x = min(max(0.0, cap_x - wide / 2.0), self.width - wide)
        painter.drawText(QRectF(x, 0, wide + 1, self._line(font)), Qt.AlignLeft | Qt.AlignVCenter, label)
        # The effective figure: a triangle under the bar and the words by it
        size, tip = self._line(font) * MARK, bottom + tick * 0.75
        foot, half = self.pointer(font)
        path = QPainterPath(QPointF(mark, tip))
        path.lineTo(QPointF(foot - half, tip + size))
        path.lineTo(QPointF(foot + half, tip + size))
        path.closeSubpath()
        painter.setRenderHint(QPainter.Antialiasing)
        painter.fillPath(path, QColor(theme["text"]))
        for number, (x, wide, text) in enumerate(self.texts(font)):
            painter.setFont(self._font(font, bold=number == 0))
            painter.setPen(QColor(theme["muted" if number else "text"]))
            painter.drawText(QRectF(x, bottom + tick, wide + 1, self._line(font)),
                             Qt.AlignLeft | Qt.AlignVCenter, text)
        painter.end()
        return image


def cap_bars(player_pc: dict | None, fight_pc: dict | None, options: dict | None, width: int,
             dark: bool, base_pt: float, names=None) -> dict[str, CapBar]:
    """The bars of a player's two sections, by key ('pen', 'crit'), from the
    fight entry's and the player's 'pen_crit' and the Settings' *options*;
    none for a player without damage to weigh, or on an entry from before
    the sources were kept (pen_crit.cap_bar)."""
    totals = player_totals(player_pc, fight_pc, options)
    bars = {}
    for key in ("pen", "crit"):
        figures = cap_bar(player_pc, fight_pc, totals, key)
        if figures is not None:
            bars[key] = CapBar(key, figures, width, dark, base_pt,
                               on=str((fight_pc or {}).get("on") or ""), names=names)
    return bars


def swatch(group: str, dark: bool, px: int, dpr: float = 1.0) -> QImage | None:
    """The legend's square for *group*, hatched for 'over-<group>', *px*
    logical pixels."""
    colours = COLOURS[bool(dark)]
    over = group.startswith(f"{OVER}-")
    group = group.removeprefix(f"{OVER}-")
    if group not in ("base", "own", "buff", "debuff") or not 0 < px <= MOST_SWATCH_PX:
        return None
    size = round(px * max(1.0, dpr))
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(QColor(colours[group]))
    if over:
        painter = QPainter(image)
        _hatch(painter, QRectF(0, 0, size, size), size / 2.2, size / 6.5)
        painter.end()
    image.setDevicePixelRatio(max(1.0, dpr))
    return image


def bar_image(url: QUrl, bars: dict[str, CapBar], font: QFont, dpr: float) -> QImage | None:
    """What a capbar: address asks for (see the module notes): a slice of one
    of *bars*, by key, or a legend's square; None for a bad address."""
    if url.scheme() != BAR_SCHEME:
        return None
    key, _slash, rest = url.path().partition("/")
    query = QUrlQuery(url)
    if key == SWATCH:
        px = query.queryItemValue("px")
        return swatch(rest, query.queryItemValue("dark") == "1", int(px) if px.isdecimal() else 0, dpr)
    bar = bars.get(key)
    return bar.image(int(rest), font, dpr) if bar is not None and rest.isdecimal() else None
