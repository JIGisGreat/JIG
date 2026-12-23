import os
import time
from pathlib import Path

from fastapi.testclient import TestClient

from jig.app import create_app
from jig.paths import IMAGE_MODEL_KINDS, Paths, resolve_paths


def test_home_puts_everything_in_one_folder():
    p = resolve_paths({"JIG_HOME": "/jig"})
    assert p == Paths.under(Path("/jig"))
    assert p.workflows == Path("/jig/data/workflows")


def test_describe_lists_every_location_models_too():
    # Preferences › System › Locations lists what this gives (E100).
    p = Paths.under(Path("/jig"))
    assert p.describe() == {
        "config": "/jig/config",
        "data": "/jig/data",
        "workflows": "/jig/data/workflows",
        "cache": "/jig/cache",
        "files": "/jig/files",
        "logs": "/jig/logs",
        "models": "/jig/data/models",
        "runtimes": "/jig/data/runtimes",
        "database": "/jig/data/database",
    }


def test_specific_variables_win_over_home():
    p = resolve_paths({"JIG_HOME": "/jig", "JIG_FILES_DIR": "/files"})
    assert p.files == Path("/files")
    assert p.data == Path("/jig/data")


def test_platform_defaults_are_per_user(monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", "/xdg/data")
    p = resolve_paths({})
    assert p.data.name == "jig"
    assert p.files == Path.home() / "JIG"


def test_prepare_clears_only_stale_scratch(tmp_path):
    paths = Paths.under(tmp_path)
    paths.tmp.mkdir(parents=True)
    old = paths.tmp / "old"
    fresh = paths.tmp / "fresh"
    old.mkdir()
    fresh.mkdir()
    day_ago = time.time() - 2 * 24 * 60 * 60
    os.utime(old, (day_ago, day_ago))
    paths.prepare()
    assert not old.exists() and fresh.exists()
    assert not paths.files.exists()  # the user's folder is created only when used


def test_engine_scratch_folder_lives_for_the_process(tmp_path):
    paths = Paths.under(tmp_path)
    app = create_app(static_dir=tmp_path / "none", paths=paths)
    with TestClient(app) as client:
        scratch = app.state.tmp
        assert scratch.is_dir() and scratch.parent == paths.tmp
        assert client.get("/api/health").json()["paths"]["workflows"] == str(paths.workflows)
    assert not scratch.exists()


def test_language_models_kept_in_models_move_into_their_folder(tmp_path):
    paths = Paths.under(tmp_path)
    paths.models.mkdir(parents=True)
    for name in ("qwen.gguf", "qwen.mmproj.gguf", "big.gguf.part", "big.download.json"):
        (paths.models / name).write_bytes(b"GGUF")
    (paths.models / "settings.json").write_text("{}")
    (paths.models / "mine").mkdir()
    (paths.models / "mine" / "small.gguf").write_bytes(b"GGUF")
    (paths.models / "ipadapter").mkdir()
    (paths.models / "ipadapter" / "depth.safetensors").write_bytes(b"{}")
    paths.prepare()
    moved = sorted(p.name for p in paths.language_models.iterdir())
    assert moved == sorted(
        [
            "qwen.gguf",
            "qwen.mmproj.gguf",
            "big.gguf.part",
            "big.download.json",
            "settings.json",
            "mine",
        ]
    )
    # A folder of the user's that isn't language models' stays.
    assert sorted(p.name for p in paths.models.iterdir()) == sorted(
        ["ipadapter", "llm", *IMAGE_MODEL_KINDS]
    )
    # It's done once, as llm/ is made: what's added beside the kinds later stays.
    (paths.models / "settings.json").write_text("{}")
    (paths.models / "upscale_models").mkdir(exist_ok=True)
    (paths.models / "upscale_models" / "x4.gguf").write_bytes(b"GGUF")
    paths.prepare()
    assert (paths.models / "settings.json").is_file()
    assert (paths.models / "upscale_models" / "x4.gguf").is_file()
