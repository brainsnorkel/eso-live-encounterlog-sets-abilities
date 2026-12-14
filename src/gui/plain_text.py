"""Design: Text from outside is never read as markup. A name in an encounter
log, an addon's version and a release's notes are written outside the app,
and whoever wrote them chose every letter. Qt decides for itself what a
text is: a label or a hover given a text that holds a tag reads it as rich
text (Qt.mightBeRichText looks at the text, not at who wrote it), and rich
text can name a picture or a style sheet, which Qt then reads from the
address it gives. So a text from outside is never given to Qt as markup.
Three guards, each of which holds without the others:

- The parser. eso_log_structures.plain_line reads the angle brackets of a
  log's line as the quotation marks that look like them, so no name of a
  log holds a tag when the engine has it.
- Each place that shows such a text. A label that only ever shows text is
  set to Qt.PlainText: the status bar's, the DPS tab's header, Settings'
  line about the addon. A page or a hover that the app builds as markup
  escapes each name it puts in (html.escape). A hover that is a text alone
  goes through plain_tip.
- The pages. A page of the app's (gui.fight_view.FightView) is served the
  pictures the app draws and nothing else: blank_resource answers every
  other address, and an address of the app's that finds nothing. An
  icon's name is a file of the icons' folder and cannot lead out of it
  (gui.icon_cache). The release notes are read by notes_document.

What was measured (Qt 6.12.1; tests/unit/test_outside_text_gui.py keeps
the first five):

- An answer of nothing does not refuse an address. When a view's
  loadResource returns nothing for a picture, Qt reads the file itself
  from the address as it was written, a plain path included. So
  blank_resource answers with a picture, one clear pixel, and with an
  empty text for anything else.
- That holds for an address of the app's own. 'icon:x' is a file's name
  to Qt as well, and with no such icon to serve it was read from disk
  (the review of pull request #433). So the view hands nothing on to Qt.
- The third guard is the weakest. On a screen scaled to 200% Qt looks
  beside the address for a picture named ...@2x before it asks the view:
  with only x@2x.png on disk, the view was asked for that one by name.
  The view can stop the read, not that look. A page must therefore not
  hold such an address at all: the first two guards are the ones that
  count, and this one is for the place that forgot.
- Qt reads a style sheet named by a <link> or by an @import, and a
  background picture, as it reads an <img>, and reads them while it parses
  the text, before anything is drawn. A document that belongs to no view
  reads them from disk without asking anyone, so notes_document's own
  document answers for itself (_Sealed).
- A Markdown link's title becomes its hover, and that hover is read as a
  label's text is.
- The game writes no angle bracket: 0 of 183,968 text fields of 60 logs
  (eso_log_structures.plain_line).

A new place that shows a name is built as markup with the name escaped, or
is made plain. The tests ask each place for a name that holds markup and
read what Qt would draw.
"""

import re
from html import escape

from PySide6 import QtGui
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QImage, QTextCharFormat, QTextCursor, QTextDocument

# The addresses a link from outside may open
WEB_SCHEMES = ("http", "https")
# Markdown as GitHub writes it, its HTML read as text
NOTES_FEATURES = QTextDocument.MarkdownDialectGitHub | QTextDocument.MarkdownNoHTML
# What stands for a picture of the notes that has no words of its own
NO_WORDS = "[picture]"
# A comment in the notes: not drawn, as before. GitHub heads the notes it
# generates from a .github/release.yml with one
_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)


def plain_tip(text: str) -> str:
    """*text* as a hover that is drawn letter for letter. A hover has no
    text format to set: Qt reads it as markup when it looks like markup. So
    a text that does not is returned as it is, and keeps the look of a
    plain hover; one that does is written escaped, its line breaks and
    spaces kept and a long line wrapped, as a plain hover's is (with
    white-space:pre a line of 60 words was one line 5,072 pixels wide)."""
    if not text or not QtGui.Qt.mightBeRichText(text):
        return text
    return f"<p style='white-space:pre-wrap'>{escape(text, quote=False)}</p>"


def is_web(address) -> bool:
    """Whether *address*, a text or a QUrl, is a web address: the only
    kind a link from outside may open."""
    url = address if isinstance(address, QUrl) else QUrl(str(address or ""))
    return url.scheme().lower() in WEB_SCHEMES


def blank_resource(resource_type):
    """The answer to an address that is not served: a picture of one clear
    pixel, an empty text for anything else. Never nothing, which Qt takes
    as leave to read the address itself (see the module)."""
    if resource_type == QTextDocument.ImageResource:
        image = QImage(1, 1, QImage.Format_ARGB32)
        image.fill(Qt.transparent)
        return image
    return ""


class _Sealed(QTextDocument):
    """A document that reads nothing from anywhere."""

    def loadResource(self, resource_type, name):
        return blank_resource(resource_type)


def notes_document(markdown: str, parent=None) -> QTextDocument:
    """A release's notes as a document for a text browser: headings, lists,
    bold and web links as Markdown gives them, and nothing that reads a
    file. HTML in the notes is text (NOTES_FEATURES), but a comment, which
    is left out; a picture is written as its words, or NO_WORDS; a link
    that is not a web address is left as its text; a link's title, its
    hover, goes through plain_tip.

    The pictures are taken out before the document has a view, so nothing
    is ever asked for them. GitHub's own notes hold none: they are a list
    of pull request titles."""
    document = _Sealed(parent)
    document.setMarkdown(_COMMENT.sub("", markdown), NOTES_FEATURES)
    spans = []
    block = document.begin()
    while block.isValid():
        it = block.begin()
        while not it.atEnd():
            fragment = it.fragment()
            spans.append((fragment.position(), fragment.length(), fragment.charFormat()))
            it += 1
        block = block.next()
    cursor = QTextCursor(document)
    for position, length, fmt in reversed(spans):
        cursor.setPosition(position)
        before = cursor.charFormat()
        cursor.setPosition(position + length, QTextCursor.KeepAnchor)
        if fmt.isImageFormat():
            words = str(fmt.property(QtGui.QTextFormat.ImageAltText) or "") or NO_WORDS
            plain = QTextCharFormat() if before.isImageFormat() or before.isAnchor() else before
            cursor.insertText(words, plain)
            continue
        changed = False
        if fmt.isAnchor() and not is_web(fmt.anchorHref()):
            fmt.setAnchor(False)
            fmt.clearProperty(QtGui.QTextFormat.AnchorHref)
            fmt.clearProperty(QtGui.QTextFormat.AnchorName)
            fmt.clearForeground()
            fmt.clearProperty(QtGui.QTextFormat.TextUnderlineStyle)
            fmt.clearProperty(QtGui.QTextFormat.FontUnderline)
            changed = True
        tip = fmt.toolTip()
        if tip and plain_tip(tip) != tip:
            fmt.setToolTip(plain_tip(tip))
            changed = True
        if changed:
            cursor.setCharFormat(fmt)
    document.clearUndoRedoStacks()
    return document
