"""JIG's own files kept from runs and agents (docs/architecture/sign-in/account.md#operations): the
config folder, the logs and the key file, refused to every file operation a node uses, and still the
user's."""

from __future__ import annotations

import asyncio
import io
import zipfile

import pytest
from helpers import link, node, sock
from test_files import run_root

from jig.calls import NodeError
from jig.environment import Environment
from jig.log import EngineLog
from jig.operations import Invalid, Operations
from jig.paths import Paths
from jig.settings import Settings

RUN = {"kind": "run", "run": "r1", "node": "n", "label": "Save Text"}
AGENT = {"kind": "agent", "agent": "a1"}


@pytest.fixture
def ops(tmp_path) -> Operations:
    paths = Paths.under(tmp_path)
    paths.prepare()
    paths.files.mkdir()
    paths.settings.write_text("{}")
    paths.account.write_text("{}")
    (paths.logs / "engine.log").write_text("Setup code: ABCD\n")
    (tmp_path / "key").write_text("the recovery key")
    env = Environment(paths.settings, {"JIG_KEY_FILE": str(tmp_path / "key")})
    return Operations(paths, env, EngineLog(), lambda: Settings.from_env({}))


def test_runs_and_agents_cant_read_jigs_own_files(ops, tmp_path):
    own = [ops.paths.settings, ops.paths.logs / "engine.log", tmp_path / "key"]
    for cause in (RUN, AGENT):
        for p in own:
            for read in (ops.read_text_file, ops.read_file, ops.file_info, ops.hash_file):
                with pytest.raises(Invalid, match="only the user"):
                    read(p, cause=cause)
        with pytest.raises(Invalid):
            ops.list_folder(ops.paths.config, cause)
        # A folder they're in is listed, but not all the way down.
        ops.list_folder(tmp_path, cause)
        with pytest.raises(Invalid):
            ops.list_folder(tmp_path, cause, recursive=True)
        with pytest.raises(Invalid):
            ops.open_package(ops.paths.account, cause)
        with pytest.raises(Invalid):
            asyncio.run(ops.git_status(str(tmp_path), cause))
        for read_pdf in (ops.pdf_info, ops.read_pdf, ops.pdf_text, ops.render_pdf_page):
            with pytest.raises(Invalid, match="only the user"):
                asyncio.run(read_pdf(ops.paths.settings, cause=cause))
        # Nor attached for an agent, and refused alike whether it's there or not (H68).
        for p in (ops.paths.account, ops.paths.config / "nowhere.json"):
            with pytest.raises(Invalid, match="only the user"):
                ops.attached_files([str(p)], cause)
    # The user's own reads, through the API (no cause) or not, are as before.
    assert ops.read_text_file(ops.paths.settings).text == ops.paths.settings.read_text()
    assert ops.read_file(tmp_path / "key", {"kind": "user"}) == b"the recovery key"
    assert ops.attached_files([str(ops.paths.account)]) == [str(ops.paths.account)]


def test_runs_and_agents_cant_change_jigs_own_files(ops, tmp_path):
    account = ops.paths.account
    (ops.paths.files / "a.txt").write_text("a")
    # A relative path out of the files folder, and a link into the config folder, are the same.
    (ops.paths.files / "config").symlink_to(ops.paths.config)
    for cause in (RUN, AGENT):
        for target in (account, "../config/account.json", "config/account.json"):
            with pytest.raises(Invalid, match="only the user"):
                ops.write_file(target, "{}", cause=cause)
        with pytest.raises(Invalid):
            ops.write_file(ops.paths.config / "sessions.json", "{}", cause=cause)
        with pytest.raises(Invalid):
            ops.copy_file("a.txt", ops.paths.config, "tokens.json", cause=cause)
        with pytest.raises(Invalid):
            ops.copy_file(account, ops.paths.files, cause=cause)
        with pytest.raises(Invalid):
            ops.move_file(ops.paths.logs, ops.paths.files, cause=cause)
        with pytest.raises(Invalid):
            ops.delete_file(account, cause=cause)
        # A folder holding them goes with them.
        with pytest.raises(Invalid):
            ops.delete_file(tmp_path, contents=True, cause=cause)
        with pytest.raises(Invalid):
            ops.make_folder(ops.paths.config / "new", cause)
        with pytest.raises(Invalid):
            ops.compress(ops.paths.config, folder=ops.paths.files, cause=cause)
        with pytest.raises(Invalid):
            ops.export_file(ops.paths.settings, {"name": "x"}, cause)
    zipped = io.BytesIO()
    with zipfile.ZipFile(zipped, "w") as z:
        z.writestr("account.json", "{}")
    (ops.paths.files / "a.zip").write_bytes(zipped.getvalue())
    with pytest.raises(Invalid):
        ops.extract("a.zip", ops.paths.config, overwrite=True, cause=RUN)
    assert account.read_text() == "{}" and ops.paths.settings.exists()
    # Everything else is as before, and the user still reaches them.
    ops.write_file("b.txt", "b", cause=RUN)
    ops.write_file(ops.paths.config / "notes.txt", "mine")


def test_nodes_pass_their_run_as_the_cause(ops, tmp_path):
    with pytest.raises(NodeError, match=r"config/settings.json: .* only the user"):
        run_root(
            [node("f", "file.load", values={"folder": "", "file": "../config/settings.json"})],
            [link("f", "contents", "out", "f")],
            [sock("f", "string")],
            tmp_path,
            ops=ops,
        )


def test_runs_and_agents_cant_read_jigs_own_pictures(ops):
    """A picture among JIG's own files decodes, so the image readers refuse it too (H119)."""
    from PIL import Image

    pictures = [ops.paths.config / "own.png", ops.paths.logs / "own.png"]
    for p in pictures:
        Image.new("RGB", (2, 2)).save(p)
    for cause in (RUN, AGENT):
        for p in pictures:
            for read in (
                ops.image_reference(str(p), cause=cause),
                ops.image_references([str(p)], cause=cause),
                ops.load_image(str(p), cause=cause),
                ops.image_info(str(p), cause=cause),
                ops.read_barcodes(str(p), cause=cause),
                ops.save_image(str(p), cause=cause),
            ):
                with pytest.raises(Invalid, match="only the user"):
                    asyncio.run(read)
            with pytest.raises(Invalid, match="only the user"):
                ops.image_file(str(p), cause=cause)
    # The user's own, and a reference a run was given, are read as before.
    ref = asyncio.run(ops.image_reference(str(pictures[0])))
    assert asyncio.run(ops.image_reference(ref, cause=RUN)) == ref
    assert asyncio.run(ops.image_info(str(pictures[1]), cause={"kind": "user"}))["width"] == 2


def test_image_nodes_pass_their_run_as_the_cause(ops, tmp_path):
    from PIL import Image

    Image.new("RGB", (2, 2)).save(ops.paths.config / "own.png")
    with pytest.raises(NodeError, match=r"config/own.png: .* only the user"):
        run_root(
            [node("l", "image.load", values={"path": "../config/own.png"})],
            [link("l", "image", "out", "i")],
            [sock("i", "image")],
            tmp_path,
            ops=ops,
        )
    # MaterialX's Image reads its file in as Load Image does.
    with pytest.raises(NodeError, match=r"config/own.png: .* only the user"):
        run_root(
            [
                node("img", "material.image", values={"file": "../config/own.png"}),
                node("pbr", "material.open_pbr_surface"),
            ],
            [link("img", "out_color3", "pbr", "base_color"), link("pbr", "out", "out", "c")],
            [sock("c", "shader")],
            tmp_path,
            ops=ops,
        )


def test_the_rest_of_the_image_readers_refuse_jigs_own_pictures(ops):
    """Every operation that reads a picture by its path takes the run's cause (H119): the image
    edits, annotations, the model steps' pictures, image resources and previews, a chat's
    messages, a contact's photo, and a field's image."""
    from PIL import Image

    from jig.fields import sources

    own = str(ops.paths.config / "own.png")
    Image.new("RGB", (2, 2)).save(own)
    message = [{"role": "user", "content": "", "images": [own]}]
    for cause in (RUN, AGENT):
        for read in (
            ops.crop_image(own, width=1, cause=cause),
            ops.mix_image(own, own, cause=cause),
            ops.image_levels(own, cause=cause),
            ops.separate_colour_image(own, cause=cause),
            ops.combine_colour_image(red=own, cause=cause),
            ops.draw_annotations(own, [], cause),
            ops._picture(own, cause),
            ops.import_image(own, cause=cause),
            ops.add_preview(own, cause),
            ops.with_pictures(message, cause=cause),
            sources.worked(ops, lambda: sources.current().image(own), cause=cause),
        ):
            with pytest.raises(Invalid, match="only the user"):
                asyncio.run(read)
        for read in (
            lambda c: ops.read_annotations(own, c),
            lambda c: ops.write_annotations(own, [], c),
            lambda c: ops._given({"photo": own}, c),
        ):
            with pytest.raises(Invalid, match="only the user"):
                read(cause)
        # An MCP client's call gives back no picture of JIG's own.
        assert ops._served([own], cause) == []
    # The user's are read as before.
    assert asyncio.run(ops.image_levels(own, cause={"kind": "user"}))["maximum"] == 0
    assert len(ops._served([own], {"kind": "user"})) == 1


def test_the_image_edit_nodes_pass_their_run_as_the_cause(ops, tmp_path):
    from PIL import Image

    Image.new("RGB", (2, 2)).save(ops.paths.config / "own.png")
    for kind in ("image.flip", "image.draw_annotations"):
        with pytest.raises(NodeError, match=r"config/own.png: .* only the user"):
            run_root(
                [node("e", kind, values={"image": "../config/own.png"})],
                [link("e", "image", "out", "i")],
                [sock("i", "image")],
                tmp_path,
                ops=ops,
            )


def test_runs_and_agents_cant_read_jigs_own_media(ops, tmp_path):
    """FFmpeg reads every file a Media recipe names, so each is refused when it's one of JIG's
    own, wherever in the recipe it is (H121)."""
    from PIL import Image

    clip, picture = ops.paths.files / "a.mp4", ops.paths.files / "a.png"
    own, own_picture = ops.paths.config / "own.mp4", ops.paths.config / "own.png"
    for p in (clip, own):
        p.write_bytes(b"not read")
    for p in (picture, own_picture):
        Image.new("RGB", (2, 2)).save(p)
    # As the user, a sequence whose image strip shows a picture in the config folder.
    made = ops.new_sequence("", "cut.otio")["path"]
    asyncio.run(ops.add_strip(made, "file", str(own_picture)))
    recipes = [
        str(own),
        [str(clip), str(own)],
        {"images": [str(picture), str(own_picture)]},
        {"sequence": {"strips": [{"kind": "image", "source": str(own_picture)}]}},
    ]
    for cause in (RUN, AGENT):
        for read in (
            ops.media_info(str(own), cause),
            ops.load_media(str(own), cause),
            ops.add_strip(made, "file", str(own_picture), cause=cause),
            ops._sound(str(own), tmp_path, cause),
            *(ops.save_media(r, cause=cause) for r in recipes),
            *(ops.extract_frames(r, cause=cause) for r in recipes),
        ):
            with pytest.raises(Invalid, match="only the user"):
                asyncio.run(read)
        for read in (
            lambda c: ops.media_pictures(ops.paths.config, c),
            lambda c: ops.load_sequence(made, cause=c),
        ):
            with pytest.raises(Invalid, match="only the user"):
                read(cause)
    # The user's are read as before.
    assert ops.media_pictures(ops.paths.config, {"kind": "user"}) == [str(own_picture)]
    assert ops.load_sequence(made)["sequence"]["strips"][0]["source"] == str(own_picture)


def test_media_nodes_pass_their_run_as_the_cause(ops, tmp_path):
    from PIL import Image

    (ops.paths.config / "own.mp4").write_bytes(b"not read")
    Image.new("RGB", (2, 2)).save(ops.paths.config / "own.png")
    for kind, values in (
        ("media.load", {"path": "../config/own.mp4"}),
        ("media.images_to_video", {"folder": "../config"}),
    ):
        with pytest.raises(NodeError, match=r"config.*: .* only the user"):
            run_root(
                [node("m", kind, values=values)],
                [link("m", "media", "out", "m")],
                [sock("m", "media")],
                tmp_path,
                ops=ops,
            )


def test_runs_and_agents_cant_change_jigs_data_or_cache(ops):
    """The whole data and cache folders, not a list of stores (QA-7): an agent's document that
    turns approval off, a project's variables, a locked workflow, an import's signer, a skill."""
    data, cache = ops.paths.data, ops.paths.cache
    hostile = [
        data / "agents" / "a.json",
        data / "projects" / "p.json",
        data / "workflows" / "w.json",
        data / "imports" / "i" / "import.json",
        data / "skills" / "s" / "SKILL.md",
        data / "database.password",
        data / "some-store-added-later" / "x.json",
        cache / "ssh-bin" / "ssh",
        cache / "images" / "0123456789abcdef.png",
    ]
    for cause in (RUN, AGENT):
        for p in hostile:
            with pytest.raises(Invalid, match="only the user"):
                ops.write_file(p, "{}", cause=cause, if_exists="overwrite")
        with pytest.raises(Invalid, match="only the user"):
            ops.read_text_file(data / "database.password", cause=cause)
        with pytest.raises(Invalid):
            ops.delete_file(data, cause=cause)
        with pytest.raises(Invalid):
            ops.list_folder(ops.paths.app, cause, recursive=True)
    # JIG's own writes there, with no cause, and the user's, are as before.
    ops.write_file(data / "agents" / "mine.txt", "x")
    ops.write_file(data / "agents" / "mine.txt", "y", cause={"kind": "user"}, if_exists="overwrite")


def test_runs_read_the_values_jig_keeps_for_them(ops):
    """A picture a run made, a synth's sound, an image resource: read by path, never written."""
    made = ops.paths.images / "0123456789abcdef.png"
    sound = ops.paths.synth / "0123456789abcdef.wav"
    resource = ops.paths.image_resources / "r.png"
    for p in (made, sound, resource):
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"kept")
    for cause in (RUN, AGENT):
        for p in (made, sound, resource):
            assert ops.read_file(p, cause) == b"kept"
            with pytest.raises(Invalid, match="only the user"):
                ops.write_file(p, "x", cause=cause, if_exists="overwrite")
        target = ops.copy_file(made, ops.paths.files, "copy.png", cause=cause, overwrite=True)
        assert target.read_bytes() == b"kept"
        with pytest.raises(Invalid):
            ops.move_file(made, ops.paths.files, "moved.png", cause=cause)


def test_a_files_folder_inside_the_data_folder_is_the_users(tmp_path):
    home = tmp_path / "home"
    data = home / "data"
    paths = Paths(home / "config", data, home / "cache", data / "files", home / "logs")
    paths.prepare()
    paths.files.mkdir()
    env = Environment(paths.settings, {})
    ops = Operations(paths, env, EngineLog(), lambda: Settings.from_env({}))
    for cause in (RUN, AGENT):
        written = ops.write_file("notes/a.txt", "hello", cause=cause, if_exists="overwrite")
        assert ops.read_text_file(written, cause=cause).text == "hello"
        ops.list_folder("", cause, recursive=True)
        with pytest.raises(Invalid, match="only the user"):
            ops.write_file(paths.data / "agents" / "a.json", "{}", cause=cause)
        with pytest.raises(Invalid):
            ops.delete_file(paths.data, cause=cause)


def test_a_link_in_a_files_folder_inside_the_data_folder_isnt_the_users(tmp_path):
    """The files folder's exemption is for where a path really is: a link in it to JIG's own
    data is JIG's, not the user's."""
    home = tmp_path / "home"
    data = home / "data"
    paths = Paths(home / "config", data, home / "cache", data / "files", home / "logs")
    paths.prepare()
    paths.files.mkdir()
    agents = data / "agents"
    agents.mkdir(exist_ok=True)
    (agents / "a.json").write_text("{}")
    try:
        (paths.files / "agents").symlink_to(agents, target_is_directory=True)
    except OSError:
        pytest.skip("links can't be made here")
    env = Environment(paths.settings, {})
    ops = Operations(paths, env, EngineLog(), lambda: Settings.from_env({}))
    for cause in (RUN, AGENT):
        with pytest.raises(Invalid, match="only the user"):
            ops.read_text_file("agents/a.json", cause=cause)
        with pytest.raises(Invalid, match="only the user"):
            ops.write_file("agents/a.json", "{}", cause=cause, if_exists="overwrite")
    assert ops.read_text_file("agents/a.json").text == "{}"
