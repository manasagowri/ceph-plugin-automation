from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.test_case_config import deep_merge, load_case_config_for_module


def test_deep_merge_nested_override():
    base = {"datastore_name": "a", "snapshot": {"name": "s1", "extra": 1}}
    override = {"snapshot": {"name": "s2"}}
    assert deep_merge(base, override) == {
        "datastore_name": "a",
        "snapshot": {"name": "s2", "extra": 1},
    }


def test_load_merges_case_config_override(tmp_path, monkeypatch):
    mod = tmp_path / "test_sample.py"
    mod.write_text("# placeholder\n")
    (tmp_path / "test_sample.yaml").write_text("datastore_name: from_disk\nsnapshot:\n  name: disk\n")
    override = tmp_path / "override.json"
    override.write_text(json.dumps({"datastore_name": "from_run", "snapshot": {"name": "run"}}))
    monkeypatch.setenv("CASE_CONFIG_OVERRIDE", str(override))
    cfg = load_case_config_for_module(mod)
    assert cfg["datastore_name"] == "from_run"
    assert cfg["snapshot"]["name"] == "run"