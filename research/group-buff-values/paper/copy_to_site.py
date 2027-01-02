"""Copies the built page and its PDF into the site folder of the publishing worktree.

    python -X utf8 copy_to_site.py <paper folder> <worktree>

The page is written with LF line ends, as the repository keeps it; the PDF byte for byte.
"""
import hashlib
import re
import sys
import zlib
from pathlib import Path

paper, tree = Path(sys.argv[1]), Path(sys.argv[2])
dest = tree / "site" / "research" / "group-buff-values"
assert dest.is_dir(), dest

page = (paper / "paper.site.html").read_bytes().replace(b"\r\n", b"\n")
assert b"[[" not in page and b"]]" not in page, "a left-over placeholder"
assert b"@" not in page.split(b"</style>", 1)[1], "an at sign outside the style rules"
(dest / "index.html").write_bytes(page)

pdf = (paper / "paper.pdf").read_bytes()
assert pdf.startswith(b"%PDF-"), "not a PDF"
# a link printed from a relative address names the folder it was printed in (until version 0.6 four did)
plain = [pdf]
for m in re.finditer(rb"stream\r?\n", pdf):
    try:
        plain.append(zlib.decompressobj().decompress(pdf[m.end():]))
    except zlib.error:
        pass
assert not any(b"file:" in b.lower() for b in plain), "a link to a file on this machine in the PDF"
(dest / "group-buff-values.pdf").write_bytes(pdf)

for name in ("index.html", "group-buff-values.pdf"):
    data = (dest / name).read_bytes()
    print(f"{name}: {len(data):,} bytes, sha256 {hashlib.sha256(data).hexdigest()[:16]}")
