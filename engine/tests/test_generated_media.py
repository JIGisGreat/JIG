"""Where generated media came from (docs/architecture/safeguards/generated-media.md): what a model
makes marked as made by a model in its file, the mark kept through edits and Save Image's and Save
Media's formats. Licences are `test_model_licences.py`'s, consent `test_likeness.py`'s, and how
each format is written `test_media_marks.py`'s."""

from __future__ import annotations

import asyncio
import io
import json
import shutil
import subprocess
import threading
import wave

import numpy as np
import OpenEXR
import pytest
from helpers import OUT, group, link, make_ops, node, sock, workflow
from image_worker import parts
from PIL import Image
from PIL.PngImagePlugin import PngInfo
from test_demand import GB, gpu
from test_files import SETTINGS
from test_image_generation import FILES as Z_FILES
from test_image_generation import run
from test_media import fresh_encoders, media_ops  # noqa: F401  (fixtures)

from jig import exr, image_resources, media, provenance
from jig.compiler import compile_workflow
from jig.executor import Executor, RunEnv
from jig.provenance import Made
from jig.registry import default_registry

Z = Made("made", ("z.safetensors",))


def png(colour=(200, 90, 30), size=(40, 30)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, colour).save(out, "PNG")
    return out.getvalue()


# ── Marked, and kept ────────────────────────────────────────────────────────


def test_vae_decode_marks_its_pictures_made_by_the_model(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, Z_FILES)
    gpu(monkeypatch, 8 * GB)

    async def go():
        out, _ = await run(ops, tmp_path)
        await ops.pytorch.stop()
        return out

    out = asyncio.run(go())
    for ref in out["images"]:
        assert provenance.of_file(ops.image_file(ref)) == Z


@pytest.mark.parametrize("format", ["png", "jpg", "webp", "exr"])
def test_save_image_keeps_the_mark_in_each_format(tmp_path, format):
    ops = make_ops(tmp_path)
    marked = ops.keep_image(png(), made=Z)
    saved = asyncio.run(ops.save_image(marked, "", "made", format=format))
    assert provenance.of_file(saved) == Z
    # What isn't a model's is saved without one.
    plain = ops.keep_image(png((1, 2, 3)))
    assert (
        provenance.of_file(asyncio.run(ops.save_image(plain, "", "plain", format=format))) is None
    )


def test_the_mark_is_iptcs_and_says_jig_and_the_model(tmp_path):
    ops = make_ops(tmp_path)
    saved = asyncio.run(ops.save_image(ops.keep_image(png(), made=Z), "", "x", format="jpg"))
    with Image.open(saved) as im:
        xmp = im.info["xmp"].decode() if isinstance(im.info["xmp"], bytes) else im.info["xmp"]
        software = im.getexif()[0x0131]
    assert "digitalsourcetype/trainedAlgorithmicMedia" in xmp and "z.safetensors" in xmp
    assert software.startswith("JIG ")
    # No prompt is written.
    assert "prompt" not in xmp.lower()


def test_an_edit_keeps_the_mark_and_a_mix_with_another_picture_is_edited(tmp_path):
    ops = make_ops(tmp_path)
    marked = ops.keep_image(png(), made=Z)
    cropped = asyncio.run(ops.crop_image(marked, 0, 0, 10, 10))
    assert provenance.of_file(ops.image_file(cropped)) == Z
    plain = ops.keep_image(png((0, 0, 200)))
    mixed = asyncio.run(ops.mix_image(marked, plain, factor=0.5))
    assert provenance.of_file(ops.image_file(mixed)) == Made("edited", ("z.safetensors",))
    both = asyncio.run(ops.mix_image(plain, plain, factor=0.5))
    assert provenance.of_file(ops.image_file(both)) is None


def test_an_upscale_model_marks_its_picture_edited_and_keeps_the_maker(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"upscale_models/2x.safetensors": 1000})
    gpu(monkeypatch, 8 * GB)
    (tmp_path / "files").mkdir()
    (tmp_path / "files/made.png").write_bytes(provenance.stamped(png(), Z))
    (tmp_path / "files/photo.png").write_bytes(png())

    async def go(picture):
        nodes = [
            node("load", "image.load_upscale_model", values={"file": "2x.safetensors"}),
            node("up", "image.upscale_image", values={"image": picture}),
        ]
        links = [
            link("load", "upscale_model", "up", "upscale_model"),
            link("up", "image", "out", "image"),
        ]
        plan = compile_workflow(
            workflow({"root": group([*nodes, OUT], links, outputs=[sock("image", "image")])}),
            default_registry(),
        )
        env = RunEnv(
            files=tmp_path / "files", settings=SETTINGS, tmp_root=tmp_path / "tmp", ops=ops
        )
        return (await Executor(plan, lambda e: None, None, env).run())["image"]

    async def both():
        out = await go("photo.png"), await go("made.png")
        await ops.pytorch.stop()
        return out

    photo, made = asyncio.run(both())
    assert provenance.of_file(ops.image_file(photo)) == Made("edited", ("2x.safetensors",))
    assert provenance.of_file(ops.image_file(made)) == Made(
        "made", ("z.safetensors", "2x.safetensors")
    )


def test_a_wav_is_marked_and_still_plays(tmp_path):
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        w.writeframes(b"\x01\x00" * 800)
    made = Made("made", ("ace.safetensors",))
    stamped = provenance.stamped(out.getvalue(), made)
    assert provenance.of_bytes(stamped) == made
    with wave.open(io.BytesIO(stamped)) as w:
        assert w.getnframes() == 800 and w.readframes(800) == b"\x01\x00" * 800


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="FFmpeg isn't installed")
@pytest.mark.parametrize("file", ["made.mp4", "made.webm"])
def test_save_media_writes_the_frames_mark(ops, file):
    shots = ops.paths.files / "shots"
    shots.mkdir(parents=True)
    for i in range(3):
        (shots / f"{i}.png").write_bytes(provenance.stamped(png((i * 80, 0, 0), (64, 48)), Z))
    found = media.folder_pictures(shots)
    recipe = media.recipe({"images": found, "frame_rate": 3}, ops.paths.files)
    path, _ = asyncio.run(ops.save_media(recipe, "", file))
    probed = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    tags = json.loads(probed.stdout)["format"].get("tags", {})
    assert provenance.from_tags(tags) == Z, tags


# ── Carried as it is ────────────────────────────────────────────────────────

# Another program's mark, written as it writes it: an element, not an attribute, and its tool.
FOREIGN = (
    '<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF '
    'xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#"><rdf:Description rdf:about="" '
    'xmlns:xmp="http://ns.adobe.com/xap/1.0/" '
    'xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/">'
    "<xmp:CreatorTool>Other Painter 3</xmp:CreatorTool>"
    "<Iptc4xmpExt:DigitalSourceType>http://cv.iptc.org/newscodes/digitalsourcetype/"
    "trainedAlgorithmicMedia</Iptc4xmpExt:DigitalSourceType>"
    "</rdf:Description></rdf:RDF></x:xmpmeta>"
)


def foreign_png(comment: str = "My holiday") -> bytes:
    out = io.BytesIO()
    info = PngInfo()
    info.add_itxt("XML:com.adobe.xmp", FOREIGN)
    info.add_text("Comment", comment)
    Image.new("RGB", (40, 30), (9, 9, 9)).save(out, "PNG", pnginfo=info)
    return out.getvalue()


def test_save_image_copies_a_png_byte_for_byte(tmp_path):
    ops = make_ops(tmp_path)
    (tmp_path / "files").mkdir()
    for name, data in (("ours.png", provenance.stamped(png(), Z)), ("theirs.png", foreign_png())):
        (tmp_path / "files" / name).write_bytes(data)
        saved = asyncio.run(ops.save_image(name, "", f"saved-{name[:-4]}", format="png"))
        assert saved.read_bytes() == data


def test_another_programs_mark_is_carried_as_written(tmp_path):
    ops = make_ops(tmp_path)
    (tmp_path / "files").mkdir()
    (tmp_path / "files/theirs.png").write_bytes(foreign_png())
    found = provenance.of_file(tmp_path / "files/theirs.png")
    assert found is not None and found == Made("made", ()) and found.foreign
    # Re-encoded, and edited, it carries their packet, never JIG's words or software.
    saved = asyncio.run(ops.save_image("theirs.png", "", "x", format="jpg"))
    cropped = ops.image_file(asyncio.run(ops.crop_image("theirs.png", 0, 0, 10, 10)))
    for path in (saved, cropped):
        with Image.open(path) as im:
            xmp = im.info.get("xmp") or im.info.get("XML:com.adobe.xmp")
            xmp = xmp.decode() if isinstance(xmp, bytes) else xmp
            assert xmp == FOREIGN
            assert "JIG" not in str(im.info.get("Comment", "")) and 0x0131 not in im.getexif()


def test_an_edits_mark_is_kept_by_annotations_segments_and_resources(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, {"segment_models/sam.safetensors": 1000})
    gpu(monkeypatch, 8 * GB)
    marked = ops.keep_image(png(), made=Z)
    layers = [{"name": "Note", "strokes": [[1, 1, 20, 20]]}]
    drawn = asyncio.run(ops.draw_annotations(marked, layers))
    assert drawn != marked and provenance.of_file(ops.image_file(drawn)) == Z

    async def segmented():
        model = await ops.segment_model("sam.safetensors")
        done = await ops.segment(model, marked, {"points": [[5, 5, 1]], "boxes": []})
        await ops.pytorch.stop()
        return done

    done = asyncio.run(segmented())
    assert provenance.of_file(ops.image_file(done["image"])) == Z
    assert provenance.of_file(ops.image_file(done["mask"])) is None
    # An image resource (and so a package) keeps it, and is clean as it is.
    clean = image_resources.clean(ops.image_file(marked).read_bytes())
    assert provenance.of_bytes(clean) == Z
    assert image_resources.clean(clean) == clean


def test_an_exrs_layer_keeps_its_files_mark(tmp_path):
    ops = make_ops(tmp_path)
    plane = np.zeros((4, 4), np.float16)
    layers = {"R": plane, "G": plane, "B": plane, "spec.R": plane}
    out = io.BytesIO()
    header = {"type": OpenEXR.scanlineimage, **provenance.exr_header(Z)}
    OpenEXR.File(header, layers).write(out)
    ref = ops.keep_image(out.getvalue(), layer="spec")
    assert provenance.of_file(ops.image_file(ref)) == Z


def test_an_exr_is_written_once_with_its_mark(tmp_path, monkeypatch):
    ops = make_ops(tmp_path)
    marked = ops.keep_image(png(), made=Z)
    exr_ref = asyncio.run(ops.save_image(marked, "", "x", format="exr"))

    def again(*args, **kwargs):
        raise AssertionError("written a second time for its header")

    monkeypatch.setattr(exr, "with_header", again)
    edited = asyncio.run(ops.save_image(str(exr_ref), "", "y", format="exr"))
    assert provenance.of_file(edited) == Z
    flipped = asyncio.run(ops.flip_image(str(exr_ref), "x"))
    assert provenance.of_file(ops.image_file(flipped)) == Z


def test_marks_are_read_off_the_event_loop(tmp_path, monkeypatch):
    ops = make_ops(tmp_path)
    marked = ops.keep_image(png(), made=Z)
    threads = []
    read = provenance.of_file

    def watched(path):
        threads.append(threading.current_thread())
        return read(path)

    monkeypatch.setattr(provenance, "of_file", watched)
    assert asyncio.run(ops.made_of(marked)) == Z
    assert threads and threading.main_thread() not in threads


def test_a_picture_sampled_from_another_is_edited(tmp_path, monkeypatch):
    ops = parts(tmp_path, monkeypatch, Z_FILES, card=None)
    monkeypatch.setattr("jig.hardware.gpus", lambda: [])
    (tmp_path / "files").mkdir()
    (tmp_path / "files/photo.png").write_bytes(png(size=(64, 64)))
    (tmp_path / "files/made.png").write_bytes(provenance.stamped(png(size=(64, 64)), Z))

    async def go(picture):
        vae = await ops.image_part("vae", "ae.safetensors")
        model = await ops.image_part("diffusion_models", "z.safetensors")
        te = await ops.image_part("text_encoders", "qwen.safetensors")
        latent = await ops.vae_encode(vae, picture)
        unsampled = await ops.vae_decode(vae, latent)
        guider = ops.guider(model, await ops.encode_prompt(te, "a fox"))
        sigmas = ops.image_sigmas(model, "simple", 2, 0.5)
        sampled = await ops.sample({"seed": 1}, guider, "euler", sigmas, latent)
        return unsampled, await ops.vae_decode(vae, sampled["latent"])

    async def both():
        out = await go("photo.png"), await go("made.png")
        await ops.pytorch.stop()
        return out

    (photo_raw, [photo, *_]), (made_raw, [made, *_]) = asyncio.run(both())
    # A photograph encoded and decoded again isn't a model's; sampled, it's a model's edit.
    assert provenance.of_file(ops.image_file(photo_raw[0])) is None
    assert provenance.of_file(ops.image_file(photo)) == Made("edited", ("z.safetensors",))
    # A picture a model made, sampled again, is still made, by both.
    assert provenance.of_file(ops.image_file(made_raw[0])) == Z
    assert provenance.of_file(ops.image_file(made)) == Z


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="FFmpeg isn't installed")
def test_save_media_reads_every_frame_of_a_sequence(ops):
    shots = ops.paths.files / "shots"
    shots.mkdir(parents=True)
    for i in range(3):
        frame = png((i * 80, 0, 0), (64, 48))
        (shots / f"{i}.png").write_bytes(provenance.stamped(frame, Z) if i == 0 else frame)
    recipe = media.recipe(
        {"images": media.folder_pictures(shots), "frame_rate": 3}, ops.paths.files
    )
    path, _ = asyncio.run(ops.save_media(recipe, "", "mixed.webm"))
    probed = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format_tags", "-of", "json", str(path)],
        capture_output=True,
        text=True,
        check=True,
    )
    tags = json.loads(probed.stdout)["format"].get("tags", {})
    # The first frame alone was a model's: what's saved is edited.
    assert provenance.from_tags(tags) == Made("edited", ("z.safetensors",)), tags
