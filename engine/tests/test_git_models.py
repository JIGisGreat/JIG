"""Models from a Git repository with LFS (docs/ai/models/model-store.md#models-from-git), listed:
addresses read as Git's, a repository listed from a shallow clone without its files' contents, LFS's
pointers read for sizes and SHA-256s, headers read through the batch API's links or from Git
itself, and the token sent to its own host alone. Downloading them is `test_git_downloads.py`'s.
Real Git serves a bare repository through `url.insteadOf` (github.com's and git.example.com's
addresses read from a folder), and LFS's batch API and its storage are served through
`web.TRANSPORT`."""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import os
import subprocess

import httpx2 as httpx
import pytest
from test_image_files import Z_IMAGE, make_safetensors
from test_model_sources import GB, QWEN, make_gguf

from jig import hardware, web
from jig.environment import Environment
from jig.log import EngineLog
from jig.operations import Operations, Unavailable
from jig.paths import Paths
from jig.runtimes import git_downloads, git_models, hub
from jig.settings import Settings

Q4, Q8 = make_gguf(QWEN, 3000), make_gguf(QWEN, 6000)
PLAIN = make_gguf(QWEN, 2000)  # committed into Git itself, not LFS
IMAGE = make_safetensors(Z_IMAGE, data=5000)
README = (
    "---\nlicense: apache-2.0\nbase_model: Qwen/Qwen3-8B\n---\n# Models\n\n"
    "Qwen3 8B in GGUF, quantized several ways for llama.cpp and the programs that use it.\n\n"
    + "More about them. "
    * 100  # past what a listing's clone has, so it's fetched
)


def pointer(data: bytes) -> bytes:
    sha = hashlib.sha256(data).hexdigest()
    return (
        f"version https://git-lfs.github.com/spec/v1\noid sha256:{sha}\nsize {len(data)}\n".encode()
    )


class Lfs:
    """LFS's batch API at github.com and git.example.com, its links to storage on another host
    with a header of their own, as GitHub's are; every request kept."""

    def __init__(self, objects: dict[str, bytes], token: str = ""):
        self.objects = {hashlib.sha256(b).hexdigest(): b for b in objects.values()}
        self.token = token
        self.seen: list[httpx.Request] = []
        self.cut = 0  # how many bytes storage gives before it stops, once
        self.expired = 0  # how many links storage refuses, as expired ones are
        self.error: object = None  # what the batch API says of each object instead of a link

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.seen.append(request)
        url = request.url
        if url.path.endswith("/info/refs") and url.host == "git.example.com":
            return httpx.Response(
                200, headers={"content-type": "application/x-git-upload-pack-advertisement"}
            )
        if url.path.endswith(".git/info/lfs/objects/batch"):
            if self.token and request.headers.get("authorization") != basic(self.token):
                return httpx.Response(401, json={"message": "Credentials needed"})
            asked = json.loads(request.content)["objects"]
            if self.error is not None:
                return httpx.Response(200, json={"objects": [{"error": self.error}]})
            objects = [
                {
                    "oid": o["oid"],
                    "size": o["size"],
                    "actions": {
                        "download": {
                            "href": f"https://lfs.storage.example/{o['oid']}",
                            "header": {"X-Signed": "yes"},
                            "expires_in": 3600,
                        }
                    },
                }
                for o in asked
            ]
            return httpx.Response(200, json={"objects": objects})
        if url.host == "lfs.storage.example":
            data = self.objects.get(url.path.strip("/"))
            if data is None or request.headers.get("x-signed") != "yes" or self.expired:
                self.expired = max(self.expired - 1, 0)
                return httpx.Response(403)
            if self.cut:
                cut, self.cut = self.cut, 0
                return httpx.Response(200, content=data[:cut])
            start = int(request.headers.get("range", "bytes=0-")[6:].rstrip("-") or 0)
            return httpx.Response(206 if start else 200, content=data[start:])
        return httpx.Response(404, text="<html>not here</html>")


def basic(token: str) -> str:
    return "Basic " + base64.b64encode(f"x-access-token:{token}".encode()).decode()


def had(o: Operations, name: str):
    found = o.runtime.model(name)
    assert found is not None
    return found["path"]


def git(cwd, env, *args):
    subprocess.run(["git", *args], cwd=cwd, env=env, check=True, capture_output=True)


@pytest.fixture(name="world")
def git_world(tmp_path, monkeypatch):
    """A bare repository `o/models` served for github.com and git.example.com, ops whose Git
    reads it, and LFS's batch API with the LFS files' contents."""
    home = tmp_path / "home"
    remote = tmp_path / "remote"
    home.mkdir()
    (home / "gitconfig").write_text(
        "[init]\n\tdefaultBranch = main\n"
        "[uploadpack]\n\tallowFilter = true\n\tallowAnySHA1InWant = true\n"
        f'[url "file://{remote}/"]\n\tinsteadOf = https://github.com/\n'
        f"\tinsteadOf = https://git.example.com/\n"
    )
    env = {
        "PATH": os.environ["PATH"],
        "HOME": str(home),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(home / "gitconfig"),
    }
    work = tmp_path / "work"
    work.mkdir()
    lfs = {
        "Qwen3-8B-Q4_K_M.gguf": Q4,
        "Qwen3-8B-Q8_0.gguf": Q8,
        "images/z-image.safetensors": IMAGE,
    }
    (work / "images").mkdir()
    for path, data in lfs.items():
        (work / path).write_bytes(pointer(data))
    (work / "Qwen3-8B-Q2_K.gguf").write_bytes(PLAIN)
    (work / "README.md").write_text(README)
    git(work, env, "init", "-q")
    git(work, env, "add", ".")
    git(work, env, "-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "models")
    git(work, env, "branch", "other")
    (remote / "o").mkdir(parents=True)
    git(tmp_path, env, "clone", "-q", "--bare", str(work), str(remote / "o" / "models"))

    served = Lfs(lfs)
    monkeypatch.setattr(web, "TRANSPORT", httpx.MockTransport(served))
    monkeypatch.setattr(hardware, "gpus", lambda: [{"name": "GPU", "total": 24 * GB, "used": 0}])
    monkeypatch.setattr(hardware, "memory", lambda: {"total": 4 * GB, "available": 2 * GB})

    def ops(**more):
        paths = Paths.under(tmp_path / "jig")
        paths.prepare()
        fixed = Settings.from_env({})
        return Operations(
            paths, Environment(paths.settings, {**env, **more}), EngineLog(), lambda: fixed
        )

    def commit(path: str, data: bytes) -> None:
        """A new commit in the repository, `path` changed in it."""
        (work / path).write_bytes(data)
        git(work, env, "add", ".")
        git(work, env, "-c", "user.name=a", "-c", "user.email=a@b", "commit", "-qm", "again")
        git(work, env, "push", "-q", str(remote / "o" / "models"), "HEAD:main")

    ops.commit = commit  # type: ignore[attr-defined]
    ops.head = lambda: subprocess.run(  # type: ignore[attr-defined]
        ["git", "rev-parse", "HEAD"], cwd=work, env=env, capture_output=True, text=True
    ).stdout.strip()
    return ops, served


def test_addresses_on_known_hosts_and_ending_in_git_are_git_repositories():
    def read(text: str, any_host: bool = False) -> tuple[str, ...]:
        src = git_models.parse(text, any_host)
        return (src.git, src.repo, src.revision, src.path, src.shown) if src else ()

    assert read("github.com/o/models") == (
        "https://github.com/o/models",
        "o/models",
        "",
        "",
        "github.com/o/models",
    )
    assert read("https://github.com/o/models/tree/dev/BF16")[2:4] == ("dev", "BF16")
    assert read("https://github.com/o/models/blob/main/m-Q4_K_M.gguf")[3] == "m-Q4_K_M.gguf"
    assert read("https://gitlab.com/group/sub/models")[1] == "group/sub/models"
    assert read("https://gitlab.com/group/sub/models/-/tree/v2/q")[1:4] == (
        "group/sub/models",
        "v2",
        "q",
    )
    assert read("https://codeberg.org/o/models/src/branch/main/q")[2:4] == ("main", "q")
    assert read("https://git.example.com/o/models.git")[0:2] == (
        "https://git.example.com/o/models.git",
        "o/models",
    )
    # Not a repository's address: another page, a release's file, a hub's, another host's.
    assert read("https://github.com/o/models/releases/download/v1/m.gguf") == ()
    assert read("https://huggingface.co/unsloth/Qwen3-8B-GGUF") == ()
    assert read("https://git.example.com/o/models") == ()
    assert read("https://git.example.com/o/models/src/branch/main", any_host=True)[2] == "main"
    # A known host's own address, so its token goes with it and its records match.
    assert read("http://www.github.com/o/models")[0] == "https://github.com/o/models"
    # An encoded part is asked as given, never as another repository; unquoted where it's shown.
    assert read("https://github.com/o%2Fx/models")[0:2] == (
        "https://github.com/o%2Fx/models",
        "o/x/models",
    )
    assert read("https://github.com/o/models%3Fa")[0] == "https://github.com/o/models%3Fa"
    assert read("https://git.example.com/a/%2e%2e/b.git")[0] == (
        "https://git.example.com/a/%2e%2e/b.git"
    )
    assert read("https://github.com/o/my%20models/tree/feat%2Fx/a%20b")[0:4] == (
        "https://github.com/o/my%20models",
        "o/my models",
        "feat/x",
        "a b",
    )
    # Hugging Face's, `.git` or not, and a mirror's, are the hub's to list.
    assert read("https://huggingface.co/unsloth/Qwen3-0.6B-GGUF.git") == ()
    assert (
        git_models.parse("https://mirror.example/o/m.git", endpoint="https://mirror.example")
        is None
    )
    assert hub.parse("https://hf.co/unsloth/Qwen3-0.6B-GGUF.git").repo == "unsloth/Qwen3-0.6B-GGUF"


def test_a_repository_lists_its_models_from_a_clone_without_their_contents(world, tmp_path):
    ops, lfs = world
    got = asyncio.run(ops().browse_models("https://github.com/o/models"))
    assert got["source"] == "github.com/o/models"
    assert [(m["name"], m["size"]) for m in got["models"]] == [
        ("Qwen3-8B-Q2_K", len(PLAIN)),  # Git's own blob, fetched for its size
        ("Qwen3-8B-Q4_K_M", len(Q4)),  # LFS's pointers' sizes
        ("Qwen3-8B-Q8_0", len(Q8)),
    ]
    # What the model is, from the smallest file's header, read from the clone: LFS isn't asked
    # for the GGUFs, only for the image model's file beside them, listed too (eb58).
    assert got["model"]["family"] == "qwen3" and got["models"][0]["place"]["where"] == "gpu"
    assert [i["name"] for i in got["images"]] == ["diffusion_models/z-image.safetensors"]
    asked = {
        o["oid"]
        for r in lfs.seen
        if r.url.path.endswith("/batch")
        for o in json.loads(r.content)["objects"]
    }
    assert asked == {hashlib.sha256(IMAGE).hexdigest()}
    # The clone is gone once it's listed.
    assert not any((tmp_path / "jig").rglob("git-models-*"))


def test_a_header_in_lfs_is_read_through_its_link_with_the_token_sent_to_its_host_alone(world):
    ops, lfs = world
    lfs.token = "ghp_secret"
    got = asyncio.run(
        ops(GITHUB_TOKEN="ghp_secret").browse_models(
            "https://github.com/o/models/blob/main/Qwen3-8B-Q8_0.gguf"
        )
    )
    assert [m["name"] for m in got["models"]] == ["Qwen3-8B-Q8_0"]
    assert got["model"]["family"] == "qwen3", got["header_error"]
    batch = [r for r in lfs.seen if "batch" in r.url.path]
    stored = [r for r in lfs.seen if r.url.host == "lfs.storage.example"]
    assert batch[0].headers["authorization"] == basic("ghp_secret")
    assert batch[0].headers["accept"] == "application/vnd.git-lfs+json"
    assert stored and all("authorization" not in r.headers for r in stored)


def test_another_hosts_batch_api_is_sent_no_token(world):
    ops, lfs = world
    got = asyncio.run(
        ops(GITHUB_TOKEN="ghp_secret", GITLAB_TOKEN="glpat_secret").browse_models(
            "https://git.example.com/o/models/src/branch/main/Qwen3-8B-Q8_0.gguf"
        )
    )
    assert got["model"]["family"] == "qwen3", got["header_error"]
    batch = [r for r in lfs.seen if "batch" in r.url.path]
    assert batch and all("authorization" not in r.headers for r in batch)


def test_a_private_repositorys_lfs_says_to_set_a_token(world):
    ops, lfs = world
    lfs.token = "ghp_secret"
    got = asyncio.run(
        ops().browse_models("https://github.com/o/models/blob/main/Qwen3-8B-Q8_0.gguf")
    )
    assert "or it's private (set GITHUB_TOKEN" in got["header_error"]


def test_only_the_pages_files_are_fetched_for_their_sizes(world, monkeypatch):
    ops, _ = world
    fetched = []
    sizes = git_models._sizes

    async def watched(found, oids, lazy):
        fetched.extend(oids if lazy else [])
        return await sizes(found, oids, lazy)

    monkeypatch.setattr(git_models, "_sizes", watched)
    got = asyncio.run(
        ops().browse_models("https://github.com/o/models/blob/main/Qwen3-8B-Q8_0.gguf")
    )
    assert [m["name"] for m in got["models"]] == ["Qwen3-8B-Q8_0"]
    assert fetched == []  # Q2_K, in Git itself, is outside the page


def test_a_readmes_card_is_read_warily():
    laughs = "a: &a [x, x, x, x, x, x, x, x, x]\n" + "".join(
        f"{c}: &{c} [{', '.join([f'*{p}'] * 9)}]\n"
        for p, c in zip("abcdefgh", "bcdefghi", strict=True)
    )
    prose = "A model of ours, quantized for llama.cpp and every program that runs one well."
    card = git_downloads.details(f"---\n{laughs}base_model: [*i, *i]\n---\n{prose}\n")
    assert card == {
        "licence": None,
        "base_model": None,
        "description": prose,
        "trigger_words": [],
    }
    card = git_downloads.details(f"---\nlicense: {'x' * 5000}\nbase_model: {{a: 1}}\n---\n")
    assert card is not None and len(card["licence"]) == git_downloads.FIELD
    assert card["base_model"] is None


def test_a_repositorys_image_model_files_are_listed_with_what_each_is(world):
    ops, _ = world
    got = asyncio.run(ops().browse_models("https://github.com/o/models/tree/other/images"))
    assert [(i["name"], i["size"], i["error"]) for i in got["images"]] == [
        ("diffusion_models/z-image.safetensors", len(IMAGE), None)
    ]


def test_another_host_is_asked_as_a_hub_then_as_git(world):
    ops, lfs = world
    got = asyncio.run(ops().browse_models("https://git.example.com/o/models"))
    assert got["source"] == "git.example.com/o/models" and len(got["models"]) == 3
    asked = [r.url.path for r in lfs.seen]
    assert asked[:2] == ["/api/models/o/models/tree/main", "/o/models/info/refs"]


def test_what_isnt_there_is_said(world, tmp_path):
    ops, _ = world
    with pytest.raises(Unavailable, match="no repository github.com/o/nothing.*GITHUB_TOKEN"):
        asyncio.run(ops().browse_models("https://github.com/o/nothing"))
    with pytest.raises(Unavailable, match="has no branch, tag or commit gone"):
        asyncio.run(ops().browse_models("https://github.com/o/models/tree/gone"))
    assert not any((tmp_path / "jig").rglob("git-models-*"))  # its clone removed
    with pytest.raises(Unavailable, match="Revision can't start with"):
        asyncio.run(ops().browse_models("https://github.com/o/models/tree/-x"))
    # A host that's neither a hub nor Git.
    with pytest.raises(Unavailable, match="isn't a model hub JIG can list"):
        asyncio.run(ops().browse_models("https://elsewhere.example/o/models"))
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(Unavailable, match="Git isn't installed"):
        asyncio.run(ops(PATH=str(empty)).browse_models("https://github.com/o/models"))
