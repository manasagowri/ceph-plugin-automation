"""Plan plugin lifecycle tests across storage systems and datastores."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Iterable

from app.services.lab_plan import PlanError

# Catalog keys → pytest file path suffixes (Test.file_path may include ::func).
LIFECYCLE_TEST_PATHS: dict[str, str] = {
    "create_datastore": "tests/datastore/test_create_datastore.py",
    "snapshot_lifecycle": "tests/snapshot/test_snapshot_lifecycle.py",
    "protect_snapshot": "tests/snapshot/test_protect_snapshot.py",
    "thin_clone": "tests/clone/test_thin_clone.py",
}


@dataclass(frozen=True)
class LifecycleStep:
    test_key: str
    test_id: str
    case_config_override: dict[str, Any]


def _sanitize_alias(alias: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", alias).strip("_").lower()


def resolve_lifecycle_test_ids(catalog: Iterable[Any]) -> dict[str, str]:
    """
    Map lifecycle planner keys to catalog test IDs by file path suffix.

    Raises ValueError if any required module is missing from the catalog.
    """
    resolved: dict[str, str] = {}
    tests = list(catalog)
    for key, suffix in LIFECYCLE_TEST_PATHS.items():
        match = None
        for test in tests:
            py_path = (getattr(test, "file_path", None) or "").split("::", 1)[0]
            if py_path.endswith(suffix):
                match = test
                break
        if match is None:
            raise ValueError(f"Catalog missing lifecycle test ending with {suffix}")
        resolved[key] = match.id
    return resolved


def plan_plugin_lifecycle(
    systems: list[dict[str, Any]],
    n: int,
    test_ids_by_key: dict[str, str],
) -> list[LifecycleStep]:
    if n < len(systems):
        raise PlanError(
            f"Datastore count {n} must be at least the number of systems ({len(systems)})"
        )

    for system in systems:
        pools = system.get("replica_pools") or []
        if not pools:
            raise PlanError(f"System {system.get('alias', '')!r} has no replica pools")

    num_systems = len(systems)
    base, rem = divmod(n, num_systems)
    steps: list[LifecycleStep] = []

    for i, system in enumerate(systems):
        count = base + (1 if i < rem else 0)
        alias = system["alias"]
        pools = system["replica_pools"]
        slug = _sanitize_alias(alias)
        target_pool = pools[1] if len(pools) > 1 else pools[0]

        for local_idx in range(count):
            ds_name = f"ds_lifecycle_{slug}_{local_idx}"
            snap_name = f"snap_lifecycle_{slug}_{local_idx}"
            clone_name = f"clone_lifecycle_{slug}_{local_idx}"

            steps.append(
                LifecycleStep(
                    test_key="create_datastore",
                    test_id=test_ids_by_key["create_datastore"],
                    case_config_override={
                        "storage_system_alias": alias,
                        "pool_name": pools[0],
                        "datastore_name": ds_name,
                    },
                )
            )
            steps.append(
                LifecycleStep(
                    test_key="snapshot_lifecycle",
                    test_id=test_ids_by_key["snapshot_lifecycle"],
                    case_config_override={
                        "datastore_name": ds_name,
                        "snapshot": {"name": snap_name, "delete_after": False},
                    },
                )
            )
            steps.append(
                LifecycleStep(
                    test_key="protect_snapshot",
                    test_id=test_ids_by_key["protect_snapshot"],
                    case_config_override={
                        "datastore_name": ds_name,
                        "snapshot": {"name": snap_name},
                    },
                )
            )
            steps.append(
                LifecycleStep(
                    test_key="thin_clone",
                    test_id=test_ids_by_key["thin_clone"],
                    case_config_override={
                        "datastore_name": ds_name,
                        "snapshot": {"name": snap_name},
                        "clone": {
                            "name": clone_name,
                            "target_pool_cell": target_pool,
                        },
                    },
                )
            )

    return steps