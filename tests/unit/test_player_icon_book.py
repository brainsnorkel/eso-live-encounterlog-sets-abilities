"""Issue #384: the AddOns folder in use, the LibCustomIcons tables read as
text, and the .dds reader (addon_folder, player_icon_book, dds_texture)."""

import os
import struct
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent / "src"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from dds_files import (
    BLUE,
    CLEAR,
    GREEN,
    RED,
    header,
    install,
    plain,
    sheet,
)

import addon_folder
import dds_texture as dds
import player_icon_book as book_of


def pixels(raw):
    return [tuple(raw[n:n + 4]) for n in range(0, len(raw), 4)]


def decode(data, *rect):
    texture = dds.parse(data)
    return pixels(dds.decode(data, texture, *(rect or (0, 0, texture.width, texture.height))))


# ---------------------------------------------------------- dds_texture --

def colour_block(first, second, picks):
    """Two 5-6-5 colours and 16 picks, the first pixel in the lowest bits."""
    return struct.pack("<HHI", first, second, sum(p << (2 * n) for n, p in enumerate(picks)))


RED565, BLUE565 = 0xF800, 0x001F


def test_dxt1_takes_its_colours_and_the_two_between():
    data = header(4, 4, b"DXT1") + colour_block(RED565, BLUE565, [0, 1, 2, 3] * 4)
    assert decode(data)[:4] == [(255, 0, 0, 255), (0, 0, 255, 255), (170, 0, 85, 255), (85, 0, 170, 255)]


def test_dxt1_with_rising_colours_has_a_clear_pixel():
    data = header(4, 4, b"DXT1") + colour_block(BLUE565, RED565, [0, 1, 2, 3] * 4)
    assert decode(data)[:4] == [(0, 0, 255, 255), (255, 0, 0, 255), (127, 0, 127, 255), CLEAR]


def test_dxt3_has_four_bits_of_alpha_a_pixel_and_never_a_clear_colour():
    alphas = sum((n % 16) << (4 * n) for n in range(16)).to_bytes(8, "little")
    data = header(4, 4, b"DXT3") + alphas + colour_block(BLUE565, RED565, [3] * 16)
    out = decode(data)
    assert [p[3] for p in out] == [n * 17 for n in range(16)]
    assert out[0][:3] == (170, 0, 85)  # four colours whatever their order


@pytest.mark.parametrize("first,second,steps", [
    (255, 0, [255, 0, 218, 182, 145, 109, 72, 36]),
    (0, 255, [0, 255, 51, 102, 153, 204, 0, 255]),
])
def test_dxt5_interpolates_its_alpha(first, second, steps):
    picks = sum((n % 8) << (3 * n) for n in range(16)).to_bytes(6, "little")
    data = header(4, 4, b"DXT5") + bytes((first, second)) + picks + colour_block(RED565, BLUE565, [0] * 16)
    assert [p[3] for p in decode(data)] == steps * 2


def test_uncompressed_pixels_by_their_masks():
    assert decode(plain(2, 1, lambda x, y: RED if x else (1, 2, 3, 4))) == [(1, 2, 3, 4), RED]
    # Red in the lowest byte, and no alpha: opaque
    data = header(1, 1, bits=32, flags=0x40, masks=(0xFF, 0xFF00, 0xFF0000, 0)) + bytes((9, 8, 7, 0))
    assert decode(data) == [(9, 8, 7, 255)]


def test_a_rectangle_is_the_same_as_the_whole_cut():
    """Any part, on the blocks' edges or not, of a picture whose sides are
    not whole blocks."""
    blocks = b"".join(colour_block(RED565 - (n << 11), BLUE565 + n, [(n + k) % 4 for k in range(16)])
                      for n in range(6))
    data = header(10, 7, b"DXT1") + blocks
    whole = decode(data)
    for x, y, w, h in ((0, 0, 10, 7), (4, 4, 4, 3), (3, 2, 5, 4), (9, 6, 1, 1), (0, 5, 10, 2)):
        assert decode(data, x, y, w, h) == [whole[row * 10 + col] for row in range(y, y + h)
                                            for col in range(x, x + w)]


@pytest.mark.parametrize("data", [
    b"", b"DDS ", b"\x89PNG" + bytes(200),
    header(4, 4, b"DXT1"),                                 # no picture
    header(4, 4, b"DXT1") + bytes(7),                      # cut short
    header(8, 8, b"DXT5") + bytes(63),
    header(4, 4, b"DX10") + bytes(64),                     # a kind not read
    header(0, 4, b"DXT1") + bytes(64),
    header(100_000, 100_000, b"DXT1") + bytes(64),
    header(4, 4, bits=16, flags=0x40, masks=(0xF800, 0x7E0, 0x1F, 0)) + bytes(64),
    header(4, 4, flags=0) + bytes(64),
    b"DDS " + bytes(200),
])
def test_a_damaged_or_other_file_is_refused(data):
    with pytest.raises(dds.DdsError):
        dds.parse(data)


def test_a_rectangle_outside_is_refused():
    data = plain(4, 4, lambda x, y: RED)
    for rect in ((0, 0, 5, 4), (-1, 0, 2, 2), (4, 0, 1, 1), (0, 0, 0, 4)):
        with pytest.raises(dds.DdsError):
            decode(data, *rect)


# --------------------------------------------------------- addon_folder --

NAME = book_of.ADDON


def user_folder(root, world="live", addon=True):
    """<root>/Elder Scrolls Online/<world> with Logs and AddOns."""
    folder = root / "Elder Scrolls Online" / world
    (folder / "Logs").mkdir(parents=True)
    (folder / "AddOns").mkdir()
    if addon:
        install(folder / "AddOns", {"@a": plain(4, 4, lambda x, y: RED)})
    return folder


def test_the_folder_beside_the_log_before_the_one_under_documents(tmp_path):
    ours, other = user_folder(tmp_path / "one"), user_folder(tmp_path / "two")
    found = addon_folder.find(NAME, log=ours / "Logs" / "Encounter.log", documents=tmp_path / "two")
    assert found == (ours / "AddOns", ours / "AddOns" / NAME, addon_folder.BESIDE_LOG)
    assert other.exists()


def test_documents_when_the_log_is_kept_elsewhere(tmp_path):
    ours = user_folder(tmp_path)
    found = addon_folder.find(NAME, log=tmp_path / "splits" / "x.log", documents=tmp_path)
    assert (found.addon, found.how) == (ours / "AddOns" / NAME, addon_folder.DOCUMENTS)
    assert addon_folder.find(NAME, documents=tmp_path) == found


def test_a_folder_without_the_addon_gives_way_to_one_with_it(tmp_path):
    test_world = user_folder(tmp_path / "pts", "pts", addon=False)
    log = test_world / "Logs" / "Encounter.log"
    ours = user_folder(tmp_path)
    assert addon_folder.find(NAME, log=log, documents=tmp_path).addon == ours / "AddOns" / NAME
    # With none anywhere, the first folder there is, to say where it looked
    bare = addon_folder.find(NAME, log=log, documents=tmp_path / "nowhere")
    assert bare == (test_world / "AddOns", None, addon_folder.BESIDE_LOG)
    assert addon_folder.find(NAME, documents=tmp_path / "nowhere") == (None, None, "")


def test_a_chosen_folder_is_the_only_one_looked_in(tmp_path):
    ours = user_folder(tmp_path / "one")
    empty = tmp_path / "AddOns"
    empty.mkdir()
    log = ours / "Logs" / "Encounter.log"
    assert addon_folder.find(NAME, chosen=empty, log=log) == (empty, None, addon_folder.CHOSEN)
    assert addon_folder.find(NAME, chosen=tmp_path / "gone", log=log).addon is None


@pytest.mark.parametrize("picked", ["AddOns", ".", "AddOns/" + NAME])
def test_the_folder_above_or_the_addons_own_will_do(tmp_path, picked):
    ours = user_folder(tmp_path)
    found = addon_folder.find(NAME, chosen=str(ours / picked))
    assert found.addon == ours / "AddOns" / NAME and found.addons == ours / "AddOns"


def test_a_backup_of_the_addon_is_not_the_addon(tmp_path):
    """The game loads a folder whose manifest has its name; the copies
    players leave beside it do not, whatever version they say."""
    addons = tmp_path / "AddOns"
    install(addons, {"@a": plain(4, 4, lambda x, y: RED)})
    (addons / NAME).rename(addons / (NAME + "-old"))
    assert addon_folder.find(NAME, chosen=addons).addon is None
    install(addons, manifest=".txt")
    assert addon_folder.find(NAME, chosen=addons).addon == addons / NAME


# ------------------------------------------------------ player_icon_book --

def read(tmp_path, still=None, moving=None, lines=(), **kw):
    return book_of.read_book(install(tmp_path, still, moving, lines, **kw))


SQUARE = plain(4, 4, lambda x, y: RED)
FILM = sheet([RED, GREEN, BLUE, RED, GREEN], 3)


def test_the_tables_and_the_version(tmp_path):
    book = read(tmp_path, {"@still": SQUARE, "@both": SQUARE}, {"@both": (FILM, 3, 2, 12.5), "dance": (FILM, 3, 2, 10)})
    assert book.version == "2026-11-30"
    assert book.players() == 2  # 'dance' is a shared picture, no player
    assert book.icon("@still") == book_of.Icon("LibCustomIcons/icons/misc/s0.dds")
    assert book.icon("@both") == book_of.Icon("LibCustomIcons/icons/misc/a0.dds", 3, 2, 12.5)
    assert book.icon("@nobody") is None and book.icon("dance") is None and book.icon("") is None
    assert book.icon("@STILL") is None  # as the addon looks it up


def test_a_player_with_both_kinds_has_the_still_one_when_nothing_moves(tmp_path):
    book = read(tmp_path, {"@both": SQUARE}, {"@both": (FILM, 3, 2, 10), "@moving": (FILM, 3, 2, 10)})
    assert not book.icon("@both", animate=False).moves
    assert book.icon("@both").moves
    assert book.icon("@moving", animate=False).moves  # all they have: its first frame is shown


def test_the_lines_the_addon_writes(tmp_path):
    book = read(tmp_path, {"@a": SQUARE, "@gone": SQUARE}, {"dance": (FILM, 3, 2, 10)}, lines=[
        's["@alias"] = s["@a"]',
        'a["@dancer"] = a["dance"]',
        '--s["@off"] = "LibCustomIcons/icons/misc/s0.dds"',
        's["@nothing"] = s["@nobody"]',
        '  s["@spaced"]="LibCustomIcons/icons/misc/s0.dds" -- a note',
        's["@gone"] = "/esoui/art/icons/class/class_nightblade.dds"',
        's["@code"] = os.execute("x")',
        'a["@short"] = {"LibCustomIcons/icons/misc/a0.dds", 3}',
        'a["@none"] = {"LibCustomIcons/icons/misc/a0.dds", 0, 2, 10}',
        'a["@odd"] = {"LibCustomIcons/icons/misc/a0.dds", 3..1, 2, 10}',
    ])
    assert book.icon("@alias") == book.icon("@a") == book.icon("@spaced")
    assert book.icon("@dancer").frames == 6
    for handle in ("@off", "@nothing", "@gone", "@code", "@short", "@none", "@odd"):
        assert book.icon(handle) is None, handle


def test_an_icon_cut_from_a_shared_picture(tmp_path):
    """The form api.lua takes and this version does not use yet:
    left, right, top, bottom, width, height."""
    book = read(tmp_path, {"@sheet": sheet([RED, GREEN, BLUE, RED], 2)}, lines=[
        's["@cut"] = {"LibCustomIcons/icons/misc/s0.dds", 4, 8, 0, 4, 8, 8}',
        'a["@film"] = {"LibCustomIcons/icons/misc/s0.dds", 2, 1, 5, 0, 8, 4, 8, 8, 8}',
        's["@bad"] = {"LibCustomIcons/icons/misc/s0.dds", 8, 12, 0, 4, 8, 8}',
        's["@nil"] = {"LibCustomIcons/icons/misc/s0.dds", 0, 4, 0, 4, 0, 0}',
    ])

    def colours(handle):
        icon = book.icon(handle)
        picture = book_of.read_picture(book, icon)
        return [set(pixels(picture.frame(n)[2])) for n in range(icon.frames)]
    assert colours("@cut") == [{GREEN}]
    assert colours("@film") == [{BLUE}, {RED}]
    for handle in ("@nil", "@bad"):  # a cut of nothing, and one past the picture's side
        assert book_of.read_picture(book, book.icon(handle)) is None, handle


def test_the_frames_left_to_right_then_down(tmp_path):
    book = read(tmp_path, moving={"@a": (FILM, 3, 2, 10)})
    picture = book_of.read_picture(book, book.icon("@a"))
    assert (picture.frames, picture.width, picture.height) == (6, 4, 4)
    assert [pixels(picture.frame(n)[2])[0] for n in range(7)] == [RED, GREEN, BLUE, RED, GREEN, CLEAR, RED]


@pytest.mark.parametrize("path", ["../secret.dds", "icons/../../secret.dds", "icons/misc/none.dds", "icons"])
def test_a_path_out_of_the_addon_or_to_nothing_is_no_icon(tmp_path, path):
    (tmp_path / "secret.dds").write_bytes(SQUARE)
    book = read(tmp_path, {"@a": SQUARE}, lines=[f's["@b"] = "LibCustomIcons/{path}"'])
    assert book_of.read_picture(book, book.icon("@b")) is None
    assert book_of.read_picture(book, book.icon("@a")) is not None


def test_a_manifest_cannot_list_a_file_outside(tmp_path):
    folder = install(tmp_path, {"@a": SQUARE})
    (tmp_path / "other.lua").write_text('s["@x"] = "LibCustomIcons/icons/misc/s0.dds"', encoding="utf-8")
    manifest = folder / "LibCustomIcons.addon"
    manifest.write_text(manifest.read_text(encoding="utf-8") + "../other.lua\n", encoding="utf-8")
    book = book_of.read_book(folder)
    assert book.icon("@a") and not book.icon("@x")


# A name is read as text before the disk is asked about it (issue #390)

BY_ITS_TEXT = [
    "//elsewhere/share/x.dds",  # another machine's share
    "\\\\elsewhere\\share\\x.dds",
    "/x.dds",  # the root of a disk
    "\\x.dds",
    "C:/x.dds",  # a drive
    "C:x.dds",
    "icons/x.dds:other",  # a stream of a file
    "../x.dds",
    "icons/../../x.dds",
    "icons\\..\\..\\x.dds",
    "icons/../misc.lua",  # back inside in the end, and refused all the same
    ".. /x.dds",  # a part Windows would shorten: it would ask for another name
    "icons/.../x.dds",
    "icons/misc./s0.dds",
    "icons/misc/s0.dds.",
    "icons/misc/s0.dds ",
    "icons/nul",  # a device of Windows: in any folder, with any ending
    "icons/NUL.dds",
    "icons/nul .dds",
    "con.lua",
    "icons/misc/aux.dds",
    "icons/prn/s0.dds",
    "icons/COM1.dds",
    "icons/lpt9.tar.dds",
    "icons/com\u00b2.dds",
    "icons/conin$",
]

IN_THE_FOLDER = [
    "icons/misc/s0.dds",
    "icons\\misc\\s0.dds",
    "icons/misc/./s0.dds",
    "icons//misc/s0.dds",
    "icons/a..b/s0.dds",
    "icons/..hidden/s0.dds",
    "icons/.hidden",
    "lang/en.lua",
    "icons/console.dds",  # no device, though it starts as one
    "icons/null/s0.dds",
    "icons/com10.dds",
    "icons/com.dds",
    "icons/misc/auxiliary.dds",
]

_DEVICE_STEMS = {"con", "prn", "aux", "nul", "conin$", "conout$",
                 *(port + n for port in ("com", "lpt") for n in "0123456789\u00b9\u00b2\u00b3")}


def _under(path, top) -> bool:
    path, top = (os.path.normcase(os.path.normpath(os.fspath(each))) for each in (path, top))
    return path == top or path.startswith(top.rstrip(os.sep) + os.sep)


class Asked:
    """What the module asked the disk while it worked: each question as
    (how, the path), and of their paths the ones outside the addon's
    folder."""

    def __init__(self):
        self.questions, self.outside, self.depth = [], [], 0


@pytest.fixture
def asked(monkeypatch, tmp_path):
    """Every question the module puts to the disk, by any of the ways that
    it or pathlib has of asking, while one of its own functions runs. A
    question about another machine's share or about a device is noted and
    not put for real: it is answered with 'not there'."""
    import builtins
    import io

    record = Asked()
    folder = tmp_path / "LibCustomIcons"
    real_folder = Path(os.path.realpath(folder))

    def note(how, path) -> bool:
        """Note the question; whether it must not be put for real."""
        text = os.fspath(path)
        record.questions.append((how, text))
        if not any(_under(text, top) or _under(top, text) for top in (folder, real_folder)):
            record.outside.append(text)
        parts = text.replace("\\", "/").split("/")
        return (text.replace("\\", "/").startswith("//")
                or any(part.partition(".")[0].rstrip(" ").lower() in _DEVICE_STEMS for part in parts))

    def watch(owner, name, how):
        real = getattr(owner, name)

        def asking(*args, **kwargs):
            path = args[0] if args else None
            if record.depth and isinstance(path, (str, os.PathLike)) and note(how, path):
                raise FileNotFoundError(os.fspath(path))
            return real(*args, **kwargs)

        monkeypatch.setattr(owner, name, asking)

    def working(name):
        real = getattr(book_of, name)

        def at_work(*args, **kwargs):
            record.depth += 1
            try:
                return real(*args, **kwargs)
            finally:
                record.depth -= 1

        monkeypatch.setattr(book_of, name, at_work)

    # is_junction and isjunction came with Python 3.12
    for name in ("resolve", "stat", "lstat", "exists", "is_file", "is_dir", "is_symlink",
                 "is_junction", "is_mount", "read_bytes", "read_text", "open", "iterdir"):
        if hasattr(Path, name):
            watch(Path, name, f"Path.{name}")
    for name in ("stat", "lstat", "access", "open", "readlink", "scandir", "listdir"):
        watch(os, name, f"os.{name}")
    for name in ("realpath", "exists", "lexists", "isfile", "isdir", "islink", "isjunction", "ismount"):
        if hasattr(os.path, name):
            watch(os.path, name, f"os.path.{name}")
    watch(builtins, "open", "open")
    watch(io, "open", "open")
    for name in ("inside", "read_book", "stamp", "read_picture"):
        working(name)
    return record


@pytest.mark.parametrize("name", BY_ITS_TEXT)
def test_a_name_that_is_no_file_of_the_folder_by_its_text_is_refused_unasked(tmp_path, asked, name):
    folder = install(tmp_path, {"@a": SQUARE})
    assert book_of.inside(folder, name) is None
    assert asked.questions == []


@pytest.mark.parametrize("name", IN_THE_FOLDER)
def test_a_name_in_the_folder_is_its_file_there_or_not(tmp_path, asked, name):
    folder = install(tmp_path, {"@a": SQUARE})
    assert book_of.inside(folder, name) == (folder / name.replace("\\", "/")).resolve()
    assert asked.outside == []


def test_the_recorder_hears_a_question_however_it_is_put(tmp_path, asked):
    """The tests here lean on it (the review of PR #444): a question about
    a path outside the folder is heard whichever function puts it, and only
    while the module is at work."""
    install(tmp_path, {"@a": SQUARE})
    outside = tmp_path / "x.dds"
    outside.write_bytes(b"")
    ways = {"os.path.realpath": os.path.realpath, "os.path.exists": os.path.exists,
            "os.path.isfile": os.path.isfile, "os.path.ismount": os.path.ismount,
            "os.stat": os.stat, "os.lstat": os.lstat,
            "os.access": lambda path: os.access(path, os.R_OK),
            "os.open": lambda path: os.close(os.open(path, os.O_RDONLY)),
            "Path.exists": lambda path: Path(path).exists(),
            "Path.stat": lambda path: Path(path).stat(),
            "Path.resolve": lambda path: Path(path).resolve(),
            "Path.read_bytes": lambda path: Path(path).read_bytes(),
            "open": lambda path: open(path, "rb").close()}
    for how, ask in ways.items():
        asked.questions.clear()
        asked.outside.clear()
        asked.depth += 1  # as while the module is at work
        try:
            ask(str(outside))
        finally:
            asked.depth -= 1
        assert how in [heard for heard, _path in asked.questions], how
        assert str(outside) in asked.outside, how
    asked.questions.clear()
    os.stat(outside)
    assert asked.questions == []


def test_a_share_or_a_device_is_noted_and_not_asked_for_real(tmp_path, asked):
    asked.depth += 1
    try:
        for path in ("//elsewhere/share/x.dds", "\\\\elsewhere\\share\\x.dds",
                     str(tmp_path / "LibCustomIcons" / "icons" / "com1.dds")):
            with pytest.raises(FileNotFoundError):
                os.stat(path)
            with pytest.raises(FileNotFoundError):
                Path(path).resolve()
    finally:
        asked.depth -= 1
    assert len(asked.questions) == 6


def test_a_list_or_a_picture_named_outside_is_never_looked_for(tmp_path, asked):
    """Neither as the tables are read, nor for the stamp that says whether
    they changed, nor when the picture is wanted."""
    folder = install(tmp_path, {"@a": SQUARE},
                     lines=['s["@b"] = "LibCustomIcons///elsewhere/share/x.dds"',
                            's["@c"] = "LibCustomIcons/C:/x.dds"',
                            's["@d"] = "LibCustomIcons/icons/nul"',
                            's["@e"] = "LibCustomIcons/icons/misc/com1.dds"'])
    manifest = folder / "LibCustomIcons.addon"
    manifest.write_text(manifest.read_text(encoding="utf-8")
                        + "//elsewhere/share/x.lua\n\\\\elsewhere\\share\\y.lua\nC:/z.lua\ncon.lua\n",
                        encoding="utf-8")
    book = book_of.read_book(folder)
    stamp = book_of.stamp(folder)
    for handle in ("@b", "@c", "@d", "@e"):
        assert book_of.read_picture(book, book.icon(handle)) is None, handle
    assert book_of.read_picture(book, book.icon("@a")) is not None
    assert asked.outside == []
    assert not [path for _how, path in asked.questions
                if Path(path).name.lower() in ("nul", "com1.dds", "con.lua")]
    # the lists outside count for nothing in the stamp, the ones inside still do
    assert stamp[-4:] == ((), (), (), ())
    assert stamp[-5] != ()


def _link(link: Path, target: Path, kind: str) -> None:
    """Make *link* lead to the folder *target*; skip the test where this
    user may not make a symbolic link (Windows without the privilege)."""
    if kind == "junction":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
        return
    try:
        link.symlink_to(target, target_is_directory=True)
    except OSError as exc:
        pytest.skip(f"no symbolic link can be made here: {exc}")


@pytest.mark.parametrize("kind", ["junction", "symbolic link"] if sys.platform == "win32" else ["symbolic link"])
def test_a_link_in_the_folder_is_no_file_and_is_not_followed(tmp_path, asked, kind):
    """The text of such a name is the folder's own: only the disk knows.
    It is asked for the link's own entry, and for nothing through it: to
    follow a link is to visit the place it leads to. So a link is no file
    wherever it leads, also to another place of the folder."""
    folder = install(tmp_path, {"@a": SQUARE})
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "s.dds").write_bytes(SQUARE)
    out, around = folder / "icons" / "out", folder / "icons" / "around"
    _link(out, elsewhere, kind)
    _link(around, folder / "icons" / "misc", kind)
    assert (out / "s.dds").read_bytes() == SQUARE
    assert (around / "s0.dds").read_bytes() == SQUARE
    for name in ("icons/out/s.dds", "icons/out", "icons/around/s0.dds", "icons\\out\\s.dds"):
        assert book_of.inside(folder, name) is None, name
    assert book_of.inside(folder, "icons/misc/s0.dds") is not None
    assert asked.outside == []
    root = Path(os.path.realpath(folder))
    links = [top / "icons" / name for top in (folder, root) for name in ("out", "around")]
    of_the_links = {(how.rpartition(".")[2], os.path.relpath(path, root).replace(os.sep, "/"))
                    for how, path in asked.questions if any(_under(path, link) for link in links)}
    assert of_the_links == {("lstat", "icons/out"), ("lstat", "icons/around")}


@pytest.mark.parametrize(("tag", "link"), [(0xA0000003, True), (0xA000000C, True),
                                           (0x9000001A, False), (0x9000601A, False), (0, False)])
def test_only_a_reparse_point_that_stands_for_another_place_is_a_link(tmp_path, monkeypatch, tag, link):
    """Windows marks more than links as reparse points: a file that a sync
    client (OneDrive) has yet to fetch is one, and stays a file. No such
    file can be made here, so the disk's answer is made up: the tag of a
    junction, of a symbolic link, and two of the sync client's."""
    folder = install(tmp_path, {"@a": SQUARE})
    real = os.lstat

    def lstat(path, *args, **kwargs):
        entry = real(path, *args, **kwargs)
        if Path(path).name != "s0.dds":
            return entry
        return types.SimpleNamespace(st_mode=entry.st_mode, st_reparse_tag=tag)

    monkeypatch.setattr(os, "lstat", lstat)
    assert (book_of.inside(folder, "icons/misc/s0.dds") is None) == link


def test_a_part_the_disk_will_not_show_is_no_file(tmp_path, monkeypatch):
    """Whether it is a link cannot be known then, so the name ends there."""
    folder = install(tmp_path, {"@a": SQUARE})
    real = os.lstat

    def lstat(path, *args, **kwargs):
        if Path(path).name == "misc":
            raise PermissionError(13, "Access is denied", str(path))
        return real(path, *args, **kwargs)

    monkeypatch.setattr(os, "lstat", lstat)
    assert book_of.inside(folder, "icons/misc/s0.dds") is None
    assert book_of.inside(folder, "icons/other/s0.dds") == folder / "icons" / "other" / "s0.dds"


@pytest.mark.parametrize("kind", ["junction", "symbolic link"] if sys.platform == "win32" else ["symbolic link"])
def test_the_addons_own_folder_may_be_a_link(tmp_path, kind):
    """A player may keep the addon, or the whole AddOns folder, in another
    place and link it. The folder is the user's own: only what is in it is
    asked about, and the files come back by the path the user gave."""
    kept = tmp_path / "kept"
    kept.mkdir()
    addon = install(kept, {"@a": SQUARE})
    (tmp_path / "AddOns").mkdir()
    linked_addon = tmp_path / "AddOns" / "LibCustomIcons"
    _link(linked_addon, addon, kind)
    _link(tmp_path / "Linked", kept, kind)
    for folder in (linked_addon, tmp_path / "Linked" / "LibCustomIcons"):
        assert book_of.inside(folder, "icons/misc/s0.dds") == folder / "icons" / "misc" / "s0.dds"
        book = book_of.read_book(folder)
        assert book.icon("@a") is not None
        assert book_of.read_picture(book, book.icon("@a")) is not None
        assert book_of.stamp(folder)[-1] != ()


def test_a_picture_behind_a_link_is_no_icon(tmp_path, asked):
    folder = install(tmp_path, {"@a": SQUARE}, lines=['s["@b"] = "LibCustomIcons/icons/out/s.dds"'])
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "s.dds").write_bytes(SQUARE)
    _link(folder / "icons" / "out", elsewhere, "junction" if sys.platform == "win32" else "symbolic link")
    book = book_of.read_book(folder)
    assert book_of.read_picture(book, book.icon("@b")) is None
    assert book_of.read_picture(book, book.icon("@a")) is not None
    assert asked.outside == []


def test_a_damaged_picture_is_no_icon(tmp_path):
    book = read(tmp_path, {"@a": b"DDS nonsense", "@b": SQUARE[:-1]})
    assert all(book_of.read_picture(book, book.icon(handle)) is None for handle in ("@a", "@b"))


def test_no_addon_is_an_empty_book(tmp_path):
    for folder in (None, tmp_path, tmp_path / "gone"):
        book = book_of.read_book(folder)
        assert not book and book.players() == 0 and book.icon("@a") is None
        assert book_of.stamp(folder) == ()


def test_an_update_of_the_addon_changes_its_stamp(tmp_path):
    folder = install(tmp_path, {"@a": SQUARE})
    before = book_of.stamp(folder)
    assert before and before == book_of.stamp(folder)
    install(tmp_path, {"@a": SQUARE}, version="2026-12-13 b")
    assert book_of.stamp(folder) != before


# ------------------------------------------- from the review of PR #392 --

def test_an_update_seen_half_written_is_read_again_when_it_is_whole(tmp_path):
    folder = install(tmp_path, still={"@a": sheet([RED], 1)})
    tables = folder / "icons" / "misc.lua"
    whole = tables.read_bytes()
    tables.unlink()
    early = book_of.stamp(folder)
    assert not book_of.read_book(folder)
    tables.write_bytes(whole)
    assert book_of.stamp(folder) != early
    assert book_of.read_book(folder).icon("@a")
    assert book_of.stamp(folder) == book_of.stamp(folder)


def test_a_frame_too_large_to_decode_in_a_blink_is_no_icon(tmp_path):
    side = book_of.MAX_FRAME
    folder = install(tmp_path, still={"@fits": header(side, side, b"DXT1") + bytes(side * side // 2),
                                      "@huge": header(side + 4, 4, b"DXT1") + bytes((side + 4) * 2)})
    book = book_of.read_book(folder)
    assert book_of.read_picture(book, book.icon("@fits")).width == side
    assert book_of.read_picture(book, book.icon("@huge")) is None


def test_a_number_past_any_float_is_a_line_skipped(tmp_path):
    endless = "9" * 400
    path = '"LibCustomIcons/icons/misc/s0.dds"'
    folder = install(tmp_path, still={"@a": sheet([RED], 1)},
                     lines=[f'a["@b"] = {{{path}, {endless}, 1, 10}}',
                            f's["@c"] = {{{path}, 0, {endless}, 0, 4, 4, 4}}'])
    book = book_of.read_book(folder)
    assert book.icon("@a") and not book.icon("@b") and not book.icon("@c")
