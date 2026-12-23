"""The Hash nodes and fingerprints (docs/library/sharing/signing.md#fingerprints)."""

import hashlib

import pytest
from helpers import link, node, sock
from test_files import run_root

from jig import files


def test_hash_text_and_hash_file_agree_with_hashlib(tmp_path):
    base = tmp_path / "files"
    base.mkdir()
    (base / "a.txt").write_bytes("héllo".encode())
    out, _ = run_root(
        [
            node("t", "text.hash", values={"algorithm": "sha256", "string": "héllo"}),
            node("f", "file.hash", values={"algorithm": "sha256", "path": "a.txt"}),
            node("m", "file.hash", values={"algorithm": "md5", "path": "a.txt"}),
        ],
        [
            link("t", "hash", "out", "t"),
            link("f", "hash", "out", "f"),
            link("m", "hash", "out", "m"),
        ],
        [sock("t", "string"), sock("f", "string"), sock("m", "string")],
        tmp_path,
    )
    want = hashlib.sha256("héllo".encode()).hexdigest()
    assert out == {"t": want, "f": want, "m": hashlib.md5("héllo".encode()).hexdigest()}


def test_hash_file_reads_large_files_in_pieces_and_refuses_folders(tmp_path):
    big = tmp_path / "big.bin"
    data = bytes(range(256)) * 9000  # more than one piece
    big.write_bytes(data)
    assert files.hash_file(big, "blake2b") == hashlib.blake2b(data).hexdigest()
    with pytest.raises(IsADirectoryError):
        files.hash_file(tmp_path)
    with pytest.raises(ValueError, match="Unknown hash"):
        files.hash_bytes(b"", "crc32")
