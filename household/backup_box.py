# SPDX-FileCopyrightText: 2026 Abdulhadi Alswied
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Opening a backup the iPhone app locked with a password (a `.yusribox` file, FN-10). Inside is a plain household.db,
the file /api/restore has always taken; this only opens it, and Yusri here never writes one.

    0-7    "YUSRIBOX"
    8      version, 1
    9      how the key is made, 1 = PBKDF2-HMAC-SHA256
    10-13  its rounds, big-endian
    14-29  salt
    30-41  nonce
    42-    AES-256-GCM of the database, then the 16-byte tag; the 42 bytes before it are authenticated too

The password is used for this one file and kept nowhere: not in the settings, a log or an error."""

import hashlib
import pathlib
import unicodedata
from typing import BinaryIO

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

from .moving import NotABackup

MAGIC = b"YUSRIBOX"
HEADER, TAG = 42, 16
# The header is read before anything in it can be trusted, so a made-up file could ask for billions of rounds and keep
# the computer busy for an hour. The iPhone writes 310,000 and refuses more than this too.
MOST_ROUNDS = 4_000_000
LONGEST_PASSWORD = 1024
CHUNK = 1024 * 1024  # opened piece by piece: a backup may be 4 GB, more than a small server's memory


def is_box(start: bytes) -> bool:
    return start.startswith(MAGIC)


def spellings(password: str) -> list[str]:
    """The same password as typed, and with its accents stored the other way: ü is one character on one device and two
    on another, and either may have made the key."""
    return list(dict.fromkeys([password, unicodedata.normalize("NFC", password), unicodedata.normalize("NFD", password)]))


def open_box(source: BinaryIO, size: int, target: pathlib.Path, password: str) -> None:
    """Writes the database inside to `target`, or raises NotABackup and leaves no file: not_a_backup, backup_newer (a
    later kind of box), backup_locked (no password given) or backup_password. A wrong password and a damaged file get
    the same answer, so nobody learns whether a guess was close."""
    source.seek(0)
    header = source.read(HEADER)
    if len(header) < HEADER or not is_box(header) or size <= HEADER + TAG:
        raise NotABackup("not_a_backup")
    if header[8] != 1 or header[9] != 1:
        raise NotABackup("backup_newer")
    rounds = int.from_bytes(header[10:14], "big")
    if not 0 < rounds <= MOST_ROUNDS:
        raise NotABackup("not_a_backup")
    if not password:
        raise NotABackup("backup_locked")
    if len(password) > LONGEST_PASSWORD:
        raise NotABackup("backup_password")
    source.seek(size - TAG)
    tag = source.read(TAG)
    for typed in spellings(password):
        key = hashlib.pbkdf2_hmac("sha256", typed.encode("utf-8", "surrogatepass"), header[14:30], rounds, 32)
        if _decrypted(source, size, target, key, header, tag):
            return
    raise NotABackup("backup_password")


def _decrypted(source: BinaryIO, size: int, target: pathlib.Path, key: bytes, header: bytes, tag: bytes) -> bool:
    """Whether the tag fits. What is written before that is known counts for nothing, so it is deleted if it doesn't."""
    opener = Cipher(algorithms.AES(key), modes.GCM(header[30:42], tag)).decryptor()
    opener.authenticate_additional_data(header)
    source.seek(HEADER)
    left, whole = size - HEADER - TAG, False
    try:
        with open(target, "wb") as out:
            while left and (chunk := source.read(min(CHUNK, left))):
                out.write(opener.update(chunk))
                left -= len(chunk)
            out.write(opener.finalize())
        whole = left == 0
    except InvalidTag:
        pass
    finally:
        if not whole:
            target.unlink(missing_ok=True)
    return whole
