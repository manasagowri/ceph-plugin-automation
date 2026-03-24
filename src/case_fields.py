"""Read common keys from per-test case YAML (see .yaml files next to test modules)."""

from __future__ import annotations

from typing import Any

from src.config import Settings


def require_str(case: dict[str, Any], key: str) -> str:
    v = case.get(key)
    if v is None or str(v).strip() == "":
        raise ValueError(f"Case YAML must define a non-empty string '{key}'.")
    return str(v)


def effective_datacenter(case: dict[str, Any], settings: Settings) -> str:
    v = case.get("datacenter")
    if v is None or v == "":
        return settings.datacenter
    return str(v)


def snapshot_index_range(case: dict[str, Any]) -> tuple[int, int, str]:
    """
    Returns (start, end_exclusive, name_prefix) for snap names: f\"{prefix}{i}\".
    Use either index_start + index_end (like Python range) or count + optional index_start.
    """
    snap = case.get("snapshot") or {}
    prefix = str(snap.get("name_prefix", "snap_"))
    if "index_start" in snap and "index_end" in snap:
        return int(snap["index_start"]), int(snap["index_end"]), prefix
    if "count" in snap:
        start = int(snap.get("index_start", 1))
        count = int(snap["count"])
        return start, start + count, prefix
    raise ValueError(
        "Case YAML must define snapshot.index_start and snapshot.index_end, "
        "or snapshot.count (with optional snapshot.index_start)."
    )


def datastore_scale_names(case: dict[str, Any]) -> list[str]:
    block = case.get("datastores")
    if not isinstance(block, dict):
        raise ValueError("Case YAML must define a top-level 'datastores' object.")
    if "index_start" not in block or "index_end" not in block:
        raise ValueError("datastores.index_start and datastores.index_end are required.")
    start = int(block["index_start"])
    end = int(block["index_end"])
    prefix = str(block.get("name_prefix", "ds_"))
    return [f"{prefix}{i}" for i in range(start, end)]


def clone_index_range(case: dict[str, Any]) -> tuple[int, int, str]:
    c = case.get("clone")
    if not isinstance(c, dict) or "index_start" not in c or "index_end" not in c:
        raise ValueError("Case YAML must define clone.index_start and clone.index_end.")
    start, end = int(c["index_start"]), int(c["index_end"])
    if end <= start:
        raise ValueError("clone.index_end must be greater than clone.index_start.")
    return start, end, str(c.get("name_prefix", "clone_"))


def clone_target_pool_cell(case: dict[str, Any]) -> str:
    c = case.get("clone") or {}
    return str(c.get("target_pool_cell", "nvme_test"))
