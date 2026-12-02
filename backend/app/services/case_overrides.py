"""Write and clean up per-result CASE_CONFIG_OVERRIDE JSON files."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from app.config import PROJECT_ROOT


class _SettingsProxy:
    """Patchable stand-in for Settings.project_root (avoids pydantic env extras)."""

    def __init__(self) -> None:
        self.project_root: Path = PROJECT_ROOT


settings = _SettingsProxy()


def _override_dir(run_id: str) -> Path:
    return Path(settings.project_root) / "storage" / "case_overrides" / run_id


def write_override_file(run_id: str, result_id: str, override: dict[str, Any]) -> Path:
    """Write override JSON under storage/case_overrides/{run_id}/{result_id}.json."""
    directory = _override_dir(run_id)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{result_id}.json"
    path.write_text(json.dumps(override), encoding="utf-8")
    return path


def cleanup_override_files(run_id: str) -> None:
    """Remove the override directory for a test run if it exists."""
    directory = _override_dir(run_id)
    if directory.exists():
        shutil.rmtree(directory, ignore_errors=True)
