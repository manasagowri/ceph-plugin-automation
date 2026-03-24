"""Load per-test YAML config: same basename as the test module, adjacent .yaml file."""

from __future__ import annotations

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
