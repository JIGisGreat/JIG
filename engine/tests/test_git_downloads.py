"""Models downloaded from a Git repository (docs/ai/models/model-store.md#models-from-git): through
LFS's links, asked for afresh as each starts or goes on, at the commit listed even when the branch
has moved since, or by Git, checked by its id, with the commit and README's card kept. The
repository and LFS are `test_git_models.py`'s; a language model in safetensors from one is converted
too."""

from __future__ import annotations

import asyncio
import hashlib
import json
import os

import pytest
from test_git_models import IMAGE, PLAIN, Q4, Q8, git, had, pointer
from test_git_models import git_world as git_world  # noqa: F401 (the `world` fixture)
from test_model_sources import QWEN, make_gguf

from jig import web
from jig.git import running
from jig.messages import message_of
from jig.operations import Invalid, NotFound, Operations, Unavailable
from jig.runtimes import downloads, git_downloads, git_lfs, git_models, hub, origins

REPO = "https://github.com/o/models"


def test_a_model_in_lfs_is_downloaded_through_a_link_asked_for_as_it_starts_and_goes_on(
    world, tmp_path
):
    ops, lfs = world
    lfs.token, lfs.cut = "ghp_secret", 1000  # storage stops partway, once

    async def go() -> Operations:
        o = ops(GITHUB_TOKEN="ghp_secret")
        with pytest.raises(Unavailable, match="stopped at 1,000"):
            await o.pull_model(REPO, "Q4_K_M")
        await o.pull_model(REPO, "Q4_K_M")
        return o

    o = asyncio.run(go())
    path = had(o, "Qwen3-8B-Q4_K_M")
    assert path.read_bytes() == Q4
    batch = [r for r in lfs.seen if "batch" in r.url.path]
    stored = [r for r in lfs.seen if r.url.host == "lfs.storage.example"]
    # A link asked for each time it started, and it went on from where it stopped.
    assert len(batch) == 2 and stored[-1].headers["range"] == "bytes=1000-"
    assert all("authorization" not in r.headers for r in stored)
    record = origins.read(path)
    assert record is not None
    assert (record["source"], record["link"]) == (
        "github.com/o/models",
        REPO,
    )
    assert record["revision"] == ops.head()
    assert record["card"]["licence"] == "apache-2.0"
    assert record["card"]["base_model"] == "Qwen/Qwen3-8B"
    assert record["card"]["description"].startswith("Qwen3 8B in GGUF")
    assert not any((tmp_path / "jig").rglob("git-models-*"))


def test_a_model_in_git_itself_is_fetched_by_git_and_offered_again_when_it_changes(world, tmp_path):
    ops, lfs = world

    async def pull() -> Operations:
        o = ops()
        await o.pull_model(REPO, "Q2_K")
        return o

    o = asyncio.run(pull())
    path = had(o, "Qwen3-8B-Q2_K")
    assert path.read_bytes() == PLAIN
    assert not any("lfs" in str(r.url) for r in lfs.seen)
    kept = origins.read(path)["files"][0]  # type: ignore[index]
    assert kept["oid"] and kept["sha256"] == hashlib.sha256(PLAIN).hexdigest()
    assert not any((tmp_path / "jig").rglob("git-models-*"))

    newer = make_gguf(QWEN, 2100)
    ops.commit("Qwen3-8B-Q2_K.gguf", newer)
    got = asyncio.run(ops().browse_models(REPO))
    assert [m["changed"] for m in got["models"]] == [True, False, False]
    o = asyncio.run(pull())
    assert path.read_bytes() == newer
    assert origins.read(path)["revision"] == ops.head()  # type: ignore[index]


def test_an_image_model_file_from_git_is_downloaded_into_its_kinds_folder(world, tmp_path):
    ops, _ = world

    async def pull() -> None:
        await ops().pull_model("https://github.com/o/models/tree/other/images")

    asyncio.run(pull())
    found = list((tmp_path / "jig").rglob("diffusion_models/z-image.safetensors"))
    assert [p.read_bytes() for p in found] == [IMAGE]
    assert origins.read(found[0])["source"] == "github.com/o/models"  # type: ignore[index]


def test_a_file_from_git_that_isnt_its_blob_is_discarded(tmp_path):
    part = tmp_path / "m.gguf.part"
    part.write_bytes(PLAIN)
    f = {"file": "m.gguf", "oid": "0" * 40, "sha256": None}
    with pytest.raises(downloads.DownloadError, match="Git's id for it doesn't match"):
        asyncio.run(downloads._check(f, tmp_path / "m.gguf", lambda n: None))
    assert not part.exists()


def test_a_link_refused_as_expired_is_asked_for_again_when_it_goes_on(world):
    ops, lfs = world
    lfs.expired = 1

    async def go() -> Operations:
        o = ops()
        with pytest.raises(Unavailable, match="answered 403"):
            await o.pull_model(REPO, "Q4_K_M")
        await o.pull_model(REPO, "Q4_K_M")
        return o

    o = asyncio.run(go())
    assert had(o, "Qwen3-8B-Q4_K_M").read_bytes() == Q4
    assert len([r for r in lfs.seen if "batch" in r.url.path]) == 2


def test_a_download_goes_on_at_the_commit_listed_after_the_branch_moves(world):
    ops, lfs = world
    lfs.cut = 1000

    async def go() -> Operations:
        o = ops()
        with pytest.raises(Unavailable, match="stopped at 1,000"):
            await o.pull_model(REPO, "Q4_K_M")
        ops.commit("Qwen3-8B-Q4_K_M.gguf", pointer(Q8))
        o.resume_model_download("Qwen3-8B-Q4_K_M")
        await o._downloaded("Qwen3-8B-Q4_K_M", None)
        return o

    o = asyncio.run(go())
    assert had(o, "Qwen3-8B-Q4_K_M").read_bytes() == Q4


@pytest.mark.parametrize("error", ["gone", {"code": 404, "message": "gone"}])
def test_an_lfs_object_it_lacks_is_said(world, error):
    ops, lfs = world
    lfs.error = error
    with pytest.raises(Unavailable, match="doesn't have a file it lists: gone"):
        asyncio.run(ops().pull_model(REPO, "Q4_K_M"))


def test_a_file_git_fetches_counts_whole_toward_the_room_it_needs(tmp_path):
    (tmp_path / "m.gguf.part").write_bytes(b"x" * 100)
    f = {"file": "m.gguf", "size": 300, "oid": "0" * 40}
    assert downloads._left(tmp_path, f, git=True) == 300  # Git starts it again
    assert downloads._left(tmp_path, {**f, "oid": None}, git=True) == 200


def test_a_language_model_in_safetensors_from_git_is_downloaded_and_converted(world, tmp_path):
    """Its config read from the clone to offer it, its weights from LFS, then converted by
    `test_converting.py`'s stand-ins, its record kept with the commit."""
    from test_converting import installed

    ops, lfs = world
    weights = b"{}" + b"\0" * 900
    lfs.objects[hashlib.sha256(weights).hexdigest()] = weights
    home, work = tmp_path / "home", tmp_path / "convert-work"
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(home / "gitconfig"),
    }
    work.mkdir()
    (work / "config.json").write_text(json.dumps({"architectures": ["Qwen3ForCausalLM"]}))
    (work / "tokenizer.json").write_text("{}")
    (work / "model.safetensors").write_bytes(pointer(weights))
    git(work, env, "init", "-q")
    git(work, env, "add", ".")
    git(work, env, "-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "model")
    git(tmp_path, env, "clone", "-q", "--bare", str(work), str(tmp_path / "remote/o/qwen"))
    installed(tmp_path / "jig")
    o = ops()
    offer = asyncio.run(o.browse_models("https://github.com/o/qwen"))["convert"]
    assert offer["architecture"] == "Qwen3ForCausalLM" and offer["error"] is None
    got = asyncio.run(o.pull_model("https://github.com/o/qwen", "Q8_0"))
    path = had(o, got["name"])
    record = origins.read(path)
    assert record is not None and record["how"] == "converted" and record["revision"]
    listed = (tmp_path / "jig/data/runtimes/llama.cpp/convert/listed").read_text().split()
    assert listed == ["config.json", "model.safetensors", "tokenizer.json"]
    assert [p.name for p in path.parent.iterdir() if p.name.endswith(".convert")] == []


def test_a_private_repositorys_refusal_keeps_its_message_id(world):
    ops, lfs = world
    lfs.token = "ghp_secret"
    with pytest.raises(Unavailable, match="or it's private") as e:
        asyncio.run(ops().pull_model(REPO, "Q4_K_M"))
    said = message_of(e.value)
    assert said is not None and said["id"].startswith("There's no repository {shown}, or")
    assert said["values"] == {"shown": "github.com/o/models", "name": "GITHUB_TOKEN"}


def test_gits_and_the_webs_errors_keep_their_message_ids(tmp_path, monkeypatch):
    src = git_models.parse(REPO)
    assert src is not None
    found = git_models.Listing(src, tmp_path, {}, {})
    slow = "Git took longer than {timeout} s and was stopped"

    async def git(*_, **__):
        raise running.GitError(slow, timeout="5")

    monkeypatch.setattr(running, "git", git)
    with pytest.raises(hub.SourceError) as e:
        asyncio.run(git_models._git(found, "init"))
    assert e.value.said() == {"id": slow, "values": {"timeout": "5"}}
    with pytest.raises(hub.SourceError) as e:
        asyncio.run(git_downloads._fetched(found, {"path": "m.gguf", "oid": "0" * 40}, print))
    assert e.value.said()["values"]["error"] == {"id": slow, "values": {"timeout": "5"}}

    unreachable = "Couldn't reach {host}"

    async def request(*_, **__):
        raise web.WebError(unreachable, host="github.com")

    monkeypatch.setattr(web, "request", request)
    with pytest.raises(hub.SourceError) as e:
        asyncio.run(git_lfs.links(src, {}, []))
    assert e.value.said() == {"id": unreachable, "values": {"host": "github.com"}}


def test_a_download_reads_its_card_only_once_its_known_and_fetches_into_a_bare_clone(
    world, monkeypatch
):
    ops, _ = world
    cards, filters = [], []
    card, git = git_downloads.card, running.git

    async def read_card(found):
        cards.append(found.commit)
        return await card(found)

    async def run(args, *rest, **kw):
        filters.extend(a for a in args if a.startswith("--filter="))
        return await git(args, *rest, **kw)

    monkeypatch.setattr(git_downloads, "card", read_card)
    monkeypatch.setattr(running, "git", run)

    async def go() -> Operations:
        o = ops()
        await o.pull_model(REPO, "Q2_K")
        return o

    o = asyncio.run(go())
    assert had(o, "Qwen3-8B-Q2_K").read_bytes() == PLAIN
    # Listed with its small blobs, then the file fetched into a clone without even those.
    listed = f"--filter=blob:limit={git_models.SMALL}"
    assert filters == [listed, "--filter=blob:none", "--filter=blob:none"]
    assert len(cards) == 1
    # One had already, or one that isn't there, is refused without its card read.
    for want in ("Q2_K", "Q3_K_S"):
        with pytest.raises((Invalid, NotFound), match="already|has no"):
            asyncio.run(ops().pull_model(REPO, want))
    assert len(cards) == 1
