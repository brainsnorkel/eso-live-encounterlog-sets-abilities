"""A copy of the app's tree for the replay checks' tests."""

import shutil
from pathlib import Path


def copied_tree(source: Path, target: Path) -> Path:
    """A copy of a tree's src/ and data/ without the 2,400 pictures, which
    no replay opens: to copy them, and to hash them for each key of the
    tree, was most of the time of a test that needs a copy (issue #519)."""
    for part in ("src", "data"):
        shutil.copytree(source / part, target / part,
                        ignore=shutil.ignore_patterns("__pycache__", "*.png", "*.jpg", "*.webp"))
    return target
