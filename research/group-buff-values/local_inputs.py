"""What a machine holds for the survey and the repository never does: the logs' folder and the salt of the players' keys.

Until the tools came into the repository (January 2027) both were written into the scripts: the folder of the
maintainer's split logs in nine of them, and the salt as a constant in scan.py. A folder's name says where somebody
keeps their logs, and a salt that anyone can read makes a player's key no better than a hash of their handle: whoever
has a key and a list of handles finds the handle by hashing each one. No key is published (the per-log files under
data/ and the tables that hold a key per player, the .pkl files, stay out of the repository), and with a drawn salt
kept out too, a key that slips out some day still names nobody.

That holds for scans made from now on. The scans behind the paper's versions up to 0.8 were keyed with the old
constant, and data/_salt beside them holds it so that their keys stay the same. It was a short string that a person
could guess and was never kept secret, so a key from those scans, or from a table made from them, protects nobody:
handle them as if they held the handles themselves, until the logs are scanned again under a drawn salt.

A script with a pool of workers asks for both before the pool starts. Each of them stops the program (SystemExit)
when it cannot answer, and a worker that stops takes its job with it: the pool starts another worker and waits for a
result that never comes (measured on Python 3.13: the script hangs and prints the message once per worker).
"""
import os
import secrets
import time

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
SPLITS_VARIABLE = "BUFF_SURVEY_SPLITS"
SALT_VARIABLE = "BUFF_SURVEY_SALT"
SALT_FILE = os.path.join(DATA, "_salt")
_salt = None


def splits():
    """The folder of the split encounter logs: the environment variable BUFF_SURVEY_SPLITS, read when called.

    There is no default, as with the blind pass's BLIND_SPLITS (site/research/group-buff-values/blind-pass/scripts/
    brun.py): a script that needs the logs stops here and says so, and one that is only imported (test_scan.py
    imports instances_all.py and rule_cover.py) never asks.
    """
    folder = os.environ.get(SPLITS_VARIABLE, "")
    if not folder:
        raise SystemExit(f"set {SPLITS_VARIABLE} to the folder of the split logs (see README.md, Running the survey)")
    if not os.path.isdir(folder):
        raise SystemExit(f"{SPLITS_VARIABLE} is {folder!r}, which is not a folder")
    return folder


def salt():
    """The salt of the players' keys, as bytes: BUFF_SURVEY_SALT, or else the file data/_salt.

    The file lies beside the scans it keyed, so a copy of data/ on another machine brings it along. A first scan
    into an empty data/ draws a random one and writes it. With scans there and no file, nothing is drawn: keys made
    with a new salt would not match the ones in the scans (formula/aab_holders.py keys the players again and joins
    them to the scans), so that stops with a message.

    Several workers of one pool may ask at once. The file is made with an exclusive open, so only one of them
    writes; the others read what it wrote.
    """
    global _salt
    if _salt is None:
        text = os.environ.get(SALT_VARIABLE, "")
        _salt = text.encode("utf-8") if text else _file_salt()
    return _salt


def _file_salt():
    for _ in range(50):
        try:
            with open(SALT_FILE, "rb") as fh:
                found = fh.read().strip()
        except FileNotFoundError:
            found = None
        if found:
            return found
        if found is None:
            if os.path.isdir(DATA) and any(name.endswith(".npz") for name in os.listdir(DATA)):
                raise SystemExit(f"data/ holds scans and no _salt: put the salt they were keyed with into {SALT_FILE}, "
                                 f"or into {SALT_VARIABLE} (see README.md, Running the survey)")
            os.makedirs(DATA, exist_ok=True)
            try:
                with open(SALT_FILE, "xb") as fh:
                    fh.write(secrets.token_hex(16).encode("ascii"))
            except FileExistsError:
                pass
        else:
            time.sleep(0.02)          # another worker has made the file and not yet written it
    raise SystemExit(f"{SALT_FILE} is empty")
