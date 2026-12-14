"""Issue #384: the AddOns folder in use, the LibCustomIcons tables read as
text, and the .dds reader (addon_folder, player_icon_book, dds_texture)."""

import os
import struct
import sys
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
]


@pytest.fixture
def asked(monkeypatch, tmp_path):
    """The paths outside the addon's folder that the disk was asked to
    resolve. One outside the test's own folder is not resolved for real:
    for a share that would be a call to another machine."""
    seen = []
    real = Path.resolve
    folder = tmp_path / "LibCustomIcons"

    def under(path, top) -> bool:
        path, top = (os.path.normcase(os.path.normpath(str(each))) for each in (path, top))
        return path == top or path.startswith(top + os.sep)

    def resolve(self, *args, **kwargs):
        if not (under(self, folder) or under(self, real(folder))):
            seen.append(str(self))
            if not (under(self, tmp_path) or under(self, real(tmp_path))):
                return self
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve)
    return seen


@pytest.mark.parametrize("name", BY_ITS_TEXT)
def test_a_name_that_leaves_the_folder_by_its_text_is_refused_unasked(tmp_path, asked, name):
    folder = install(tmp_path, {"@a": SQUARE})
    assert book_of.inside(folder, name) is None
    assert asked == []


@pytest.mark.parametrize("name", ["icons/misc/s0.dds", "icons\\misc\\s0.dds", "icons/misc/./s0.dds",
                                  "icons/a..b/s0.dds", "icons/..hidden/s0.dds", "lang/en.lua"])
def test_a_name_in_the_folder_is_its_file_there_or_not(tmp_path, asked, name):
    folder = install(tmp_path, {"@a": SQUARE})
    assert book_of.inside(folder, name) == (folder / name.replace("\\", "/")).resolve()
    assert asked == []


def test_a_list_or_a_picture_named_outside_is_never_looked_for(tmp_path, asked):
    """Neither as the tables are read, nor for the stamp that says whether
    they changed, nor when the picture is wanted."""
    folder = install(tmp_path, {"@a": SQUARE},
                     lines=['s["@b"] = "LibCustomIcons///elsewhere/share/x.dds"',
                            's["@c"] = "LibCustomIcons/C:/x.dds"'])
    manifest = folder / "LibCustomIcons.addon"
    manifest.write_text(manifest.read_text(encoding="utf-8")
                        + "//elsewhere/share/x.lua\n\\\\elsewhere\\share\\y.lua\nC:/z.lua\n", encoding="utf-8")
    book = book_of.read_book(folder)
    stamp = book_of.stamp(folder)
    assert book_of.read_picture(book, book.icon("@b")) is None
    assert book_of.read_picture(book, book.icon("@c")) is None
    assert book_of.read_picture(book, book.icon("@a")) is not None
    assert asked == []
    # the lists outside count for nothing in the stamp, the ones inside still do
    assert stamp[-3:] == ((), (), ())
    assert stamp[-4] != ()


def test_a_link_in_the_folder_that_leads_out_is_no_file(tmp_path):
    """The text of such a name is the folder's own: only the disk knows."""
    folder = install(tmp_path, {"@a": SQUARE})
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    (elsewhere / "s.dds").write_bytes(SQUARE)
    link = folder / "icons" / "out"
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(elsewhere), str(link))
    else:
        link.symlink_to(elsewhere, target_is_directory=True)
    assert (link / "s.dds").read_bytes() == SQUARE
    assert book_of.inside(folder, "icons/out/s.dds") is None
    assert book_of.inside(folder, "icons/misc/s0.dds") is not None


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
