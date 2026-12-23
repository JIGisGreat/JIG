"""JIG's version and build, wherever they're asked
(docs/architecture/deployment/running.md#version)."""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import tomllib

import pytest
from test_operations import client, one

from jig import version

ROOT = version.REPO


def test_the_engine_and_the_editor_have_one_version():
    """`package.json` spells it as npm's semver does (0.1.0-dev.0), `pyproject.toml` as Python's
    (0.1.0.dev0): the same version."""
    engine = tomllib.loads((ROOT / "engine/pyproject.toml").read_text())["project"]["version"]
    editor = json.loads((ROOT / "package.json").read_text())["version"]
    assert re.sub(r"-dev\.(\d+)$", r".dev\1", editor) == engine
    assert engine == version.VERSION


def test_the_image_names_its_build_and_a_source_tree_asks_git(tmp_path):
    assert version.build({"JIG_BUILD": " v0.1-test.1 \n"}, tmp_path) == "v0.1-test.1"
    assert version.build({}, tmp_path) == ""  # not a checkout


@pytest.mark.skipif(shutil.which("git") is None, reason="needs Git")
def test_a_checkout_is_named_by_its_tag_and_marked_dirty_when_changed(tmp_path):
    def git(*args: str) -> None:
        subprocess.run(
            ["git", "-c", "user.name=JIG", "-c", "user.email=jig@localhost", *args],
            cwd=tmp_path,
            check=True,
            capture_output=True,
        )

    git("init", "-q")
    (tmp_path / "a.txt").write_text("a")
    git("add", "a.txt")
    git("commit", "-q", "-m", "a")
    git("tag", "v0.1-test.1")
    assert version.build({}, tmp_path) == "v0.1-test.1"
    (tmp_path / "a.txt").write_text("b")
    assert version.describe(tmp_path) == "v0.1-test.1-dirty"
    assert not (tmp_path / ".git/index.lock").exists()


def test_health_system_and_the_node_say_which_jig_this_is(tmp_path):
    c = client(tmp_path)
    expected = {"version": version.VERSION, "build": version.BUILD, "source": version.SOURCE}
    health = c.get("/api/health").json()
    assert {k: health[k] for k in expected} == expected
    system = c.get("/api/system").json()
    assert {k: system[k] for k in expected} == expected
    # The node gives all of /api/system, each its own output.
    types = {"pid": "int", "paths": "json"}
    for key, value in system.items():
        assert one(c, "system.about", {}, key, types.get(key, "string"))["outputs"]["r"] == value


def test_the_source_is_the_packages_source_address():
    """Where JIG's source is, as `pyproject.toml`'s `[project.urls]` names it
    (docs/architecture/deployment/releases.md#source-code)."""
    urls = tomllib.loads((ROOT / "engine/pyproject.toml").read_text())["project"]["urls"]
    assert urls["Source"] == version.SOURCE and version.SOURCE.startswith("https://")
    assert version.source("not-a-package-jig-has") == ""


def test_the_package_names_its_build_unless_the_image_does(tmp_path):
    package = tmp_path / "jig"
    package.mkdir()
    assert version.build({}, tmp_path, package) == ""
    (package / "BUILD").write_text("v0.2-test.3\n")
    assert version.build({}, tmp_path, package) == "v0.2-test.3"
    assert version.build({"JIG_BUILD": "v0.2-test.4"}, tmp_path, package) == "v0.2-test.4"


def test_the_editor_is_the_repositorys_build_else_the_packages(tmp_path):
    package = tmp_path / "engine/jig"
    assert version.editor({}, tmp_path, package) == package / "editor"
    (tmp_path / "build").mkdir()
    (tmp_path / "build/index.html").write_text("<!doctype html>")
    assert version.editor({}, tmp_path, package) == tmp_path / "build"
    named = {"JIG_STATIC_DIR": str(tmp_path / "elsewhere")}
    assert version.editor(named, tmp_path, package) == tmp_path / "elsewhere"
