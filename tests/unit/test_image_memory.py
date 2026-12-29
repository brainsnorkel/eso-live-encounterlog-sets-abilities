"""No view is taken of an image that nothing holds.

QImage's constBits() and bits() give a view of the image's own memory, and the
view does not hold the image. Asked of an image that a call has just returned,
as in small.convertToFormat(...).constBits(), the memory is given back before
it is read. On Linux its first 16 bytes are written over by then: in 2,000 of
2,000 readings of a picture of 16 px a side (Qt 6.11.2 and 6.12.1, 2026-12-29),
and in none of 2,000 on Windows. So 4 of the 256 pixels by which a marker's
picture is judged were none of the picture's, and one with nothing to see
passed for one with a colour. The tests of those pictures fail there on Linux
alone; this one fails everywhere.

A player's icon was read the same way and was never misread: of 5,669 icons
read on Linux (9,163 pictures) none was. Its picture is in the format asked for
before the call, and an image converted to the format it has shares the memory
of the one that is held. That is luck, not a rule, so it is held as well.
"""
import ast
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
VIEWS = ("constBits", "bits")


def unheld(source: str) -> list:
    """The lines on which a call's own result is asked for its bits."""
    return [node.lineno for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr in VIEWS and isinstance(node.func.value, ast.Call)]


def test_every_view_is_of_an_image_that_is_held():
    found = []
    for folder in ("src", "scripts", "tests"):
        for path in sorted((REPO / folder).rglob("*.py")):
            source = path.read_text(encoding="utf-8")
            if any(f".{view}()" in source for view in VIEWS):
                found += [f"{path.relative_to(REPO).as_posix()}:{line}" for line in unheld(source)]
    assert found == []


def test_the_check_tells_the_two_apart():
    assert unheld("data = bytes(small.convertToFormat(kind).constBits())") == [1]
    assert unheld("held = small.convertToFormat(kind)\ndata = bytes(held.constBits())") == []
