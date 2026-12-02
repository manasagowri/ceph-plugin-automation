"""Unit tests for per-result case config override files."""

import json

from app.services import case_overrides
from app.services.case_overrides import cleanup_override_files, write_override_file


def test_write_and_cleanup(tmp_path, monkeypatch):
    monkeypatch.setattr(
        case_overrides,
        "settings",
        type("Settings", (), {"project_root": tmp_path})(),
    )
    path = write_override_file("run1", "res1", {"datastore_name": "x"})
    assert path.is_file()
    assert path == tmp_path / "storage" / "case_overrides" / "run1" / "res1.json"
    assert json.loads(path.read_text(encoding="utf-8")) == {"datastore_name": "x"}
    cleanup_override_files("run1")
    assert not path.exists()
    assert not (tmp_path / "storage" / "case_overrides" / "run1").exists()
