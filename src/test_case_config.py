"""Load per-test YAML config: same basename as the test module, adjacent .yaml file."""

from __future__ import annotations

import json
import os
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml


@lru_cache(maxsize=32)
def _read_case_yaml_file(yaml_path: str) -> str:
    path = Path(yaml_path)
    if not path.is_file():
        raise FileNotFoundError(
            f"Missing test case config YAML (expected next to test module): {path}"
        )
    return path.read_text(encoding="utf-8")


def load_case_yaml_for_module(module_file: str | Path) -> dict[str, Any]:
    path = Path(module_file).resolve().with_suffix(".yaml")
    text = _read_case_yaml_file(str(path))
    data = yaml.safe_load(text)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"YAML root must be a mapping (object), not {type(data).__name__}: {path}")
    return data


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    out = deepcopy(base)
    for key, value in override.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = deepcopy(value)
    return out


def _load_override_file(path: str) -> dict[str, Any]:
    text = Path(path).read_text(encoding="utf-8")
    if path.endswith((".yaml", ".yml")):
        data = yaml.safe_load(text)
    else:
        data = json.loads(text)
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"CASE_CONFIG_OVERRIDE root must be a mapping: {path}")
    return data


def load_case_config_for_module(module_file: str | Path) -> dict[str, Any]:
    base = load_case_yaml_for_module(module_file)
    override_path = os.environ.get("CASE_CONFIG_OVERRIDE", "").strip()
    if not override_path:
        return base
    return deep_merge(base, _load_override_file(override_path))
