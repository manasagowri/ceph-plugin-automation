"""Plan plugin lifecycle tests across storage systems and datastores."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.services.lab_plan import PlanError


@dataclass(frozen=True)
class LifecycleStep:
    test_key: str
    test_id: str
    case_config_override: dict[str, Any]


def _sanitize_alias(alias: str) -> str:
    return re.sub(r"[^a-zA-Z0-9]+", "_", alias).strip("_").lower()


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
                        "clone": {
                            "name": clone_name,
                            "target_pool_cell": target_pool,
                        },
                    },
                )
            )

    return steps