"""The mark as each format holds it (docs/architecture/safeguards/generated-media.md#by-format):
written in UTF-8 and read back whole, names with commas kept as one, JIG's own mark written again
in place, and what a person or another program wrote never replaced."""

from __future__ import annotations

import io
import struct
import wave
import zlib

import numpy as np
import OpenEXR
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from jig import exr, provenance
from jig.provenance import Made
from jig.provenance.reading import _of

ODD = Made("edited", ("モデル é.safetensors", "lora, v2.safetensors", 'say "hi".pt'))


def png(info: PngInfo | None = None) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (20, 10), (1, 2, 3)).save(out, "PNG", pnginfo=info)
    return out.getvalue()


def texts(data: bytes) -> list[tuple[bytes, bytes]]:
    """A PNG's text chunks, their kind and keyword."""
    found, at = [], 8
    while at + 8 <= len(data):
        size, kind = struct.unpack(">I4s", data[at : at + 8])
        if kind in (b"tEXt", b"zTXt", b"iTXt"):
            found.append((kind, data[at + 8 : at + 8 + size].split(b"\0", 1)[0]))
        at += 12 + size
    return found


def test_names_any_program_could_give_are_read_back_whole():
    for stamped in (provenance.stamped(png(), ODD), provenance.stamped(wav(), ODD)):
        assert provenance.of_bytes(stamped) == ODD
    with Image.open(io.BytesIO(provenance.stamped(png(), ODD))) as im:
        assert im.info["Comment"] == ODD.words and "モデル" in im.info["Comment"]
    assert provenance.from_words(ODD.words) == ODD
    assert provenance.from_tags({"comment": ODD.words}) == ODD
    assert provenance.from_header(provenance.exr_header(ODD)) == ODD


def test_jigs_own_mark_is_written_again_in_place_whatever_its_chunk():
    info = PngInfo()
    old = Made("made", ("old.safetensors",))
    info.add_text("Comment", old.words, zip=True)  # a zTXt, as another program might save it
    info.add_text("Software", "JIG 0.1.0")
    again = provenance.stamped(png(info), ODD)
    assert provenance.of_bytes(again) == ODD
    keys = [k for _, k in texts(again)]
    assert keys.count(b"Comment") == 1 and keys.count(b"Software") == 1
    assert all(kind == b"iTXt" for kind, _ in texts(again))


def test_a_persons_comment_and_xmp_are_never_replaced():
    info = PngInfo()
    info.add_text("Comment", "Our trip, 2019")
    info.add_itxt("XML:com.adobe.xmp", "<x:xmpmeta>their own</x:xmpmeta>")
    stamped = provenance.stamped(png(info), ODD)
    with Image.open(io.BytesIO(stamped)) as im:
        assert im.info["Comment"] == "Our trip, 2019"
        assert im.info["XML:com.adobe.xmp"] == "<x:xmpmeta>their own</x:xmpmeta>"
        assert im.info["Software"].startswith("JIG ")
    assert [k for _, k in texts(stamped)].count(b"Comment") == 1


def wav(info: bytes = b"") -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        w.writeframes(b"\x01\x00" * 80)
    data = out.getvalue()
    if info:
        body = data[12:] + b"LIST" + struct.pack("<I", 4 + len(info)) + b"INFO" + info
        data = b"RIFF" + struct.pack("<I", 4 + len(body)) + b"WAVE" + body
    return data


def chunks(data: bytes) -> list[bytes]:
    found, at = [], 12
    while at + 8 <= len(data):
        kind, size = data[at : at + 4], struct.unpack("<I", data[at + 4 : at + 8])[0]
        found.append(kind)
        at += 8 + size + size % 2
    return found


def test_a_wav_has_one_list_chunk_however_often_its_marked():
    twice = provenance.stamped(provenance.stamped(wav(), Made()), ODD)
    assert chunks(twice).count(b"LIST") == 1
    assert provenance.of_bytes(twice) == ODD
    with wave.open(io.BytesIO(twice)) as w:
        assert w.readframes(80) == b"\x01\x00" * 80
    # A person's comment there stays, and JIG's isn't added beside it.
    theirs = b"ICMT" + struct.pack("<I", 6) + b"Hello\0" + b"IART" + struct.pack("<I", 4) + b"Me!\0"
    kept = provenance.stamped(wav(theirs), ODD)
    assert chunks(kept).count(b"LIST") == 1
    assert b"Hello\0" in kept and b"Me!\0" in kept and b"ISFT" in kept
    assert provenance.of_bytes(kept) is None


def big_exr(comments: str | None = None) -> bytes:
    out = io.BytesIO()
    header = {"compression": OpenEXR.NO_COMPRESSION, "type": OpenEXR.scanlineimage}
    if comments is not None:
        header["comments"] = comments
    plane = np.zeros((512, 512), np.float32)
    OpenEXR.File(header, {"R": plane, "G": plane, "B": plane}).write(out)
    return out.getvalue()


class Counted(io.BytesIO):
    read_bytes = 0

    def read(self, size: int | None = -1, /) -> bytes:
        got = super().read(size)
        self.read_bytes += len(got)
        return got

    def readinto(self, into, /) -> int:
        got = super().readinto(into)
        self.read_bytes += got
        return got


def test_an_exrs_mark_is_read_from_its_header_alone():
    data = provenance.stamped(big_exr(), ODD)
    stream = Counted(data)
    assert _of(stream) == ODD
    assert stream.read_bytes < len(data) // 50


def test_an_exrs_own_comments_are_kept():
    data = provenance.stamped(big_exr("Plate 12, take 3"), ODD)
    header = exr.header(data)
    assert header["comments"] == "Plate 12, take 3"
    assert provenance.of_bytes(data) == ODD  # its own attributes say so


def test_a_zipped_itxt_is_read():
    body = b"Comment\0\1\0\0\0" + zlib.compress(ODD.words.encode())
    chunk = struct.pack(">I", len(body)) + b"iTXt" + body
    chunk += struct.pack(">I", zlib.crc32(b"iTXt" + body))
    data = png()
    at = data.index(b"IDAT") - 4
    marked = data[:at] + chunk + data[at:]
    again = provenance.stamped(marked, Made())
    assert [k for _, k in texts(again)].count(b"Comment") == 1
    assert provenance.of_bytes(again) == Made()
