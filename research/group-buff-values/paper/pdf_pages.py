"""Render the pages of a PDF to PNG files with Qt's PDF module.

Run: python -X utf8 pdf_pages.py <pdf> <out folder> [width in pixels]
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QGuiApplication, QImage, QPainter  # noqa: E402
from PySide6.QtPdf import QPdfDocument  # noqa: E402


def main():
    pdf, out = sys.argv[1], sys.argv[2]
    width = int(sys.argv[3]) if len(sys.argv) > 3 else 1100
    app = QGuiApplication([])  # noqa: F841
    doc = QPdfDocument()
    doc.load(pdf)
    os.makedirs(out, exist_ok=True)
    for old in os.listdir(out):
        if old.startswith("page-") and old.endswith(".png"):
            os.remove(os.path.join(out, old))
    n = doc.pageCount()
    for i in range(n):
        pts = doc.pagePointSize(i)
        size = QSize(width, round(width * pts.height() / pts.width()))
        img = doc.render(i, size)
        page = QImage(size, QImage.Format_RGB32)
        page.fill(0xFFFFFFFF)
        p = QPainter(page)
        p.drawImage(0, 0, img)
        p.end()
        page.save(os.path.join(out, f"page-{i + 1:02d}.png"))
    print(n, "pages")


if __name__ == "__main__":
    main()
