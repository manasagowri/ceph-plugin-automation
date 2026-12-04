"""Unit tests for Mode 2 lifecycle catalog path resolution and schema."""

from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.schemas.test_run import LifecycleRunCreate
from app.services.lifecycle_plan import LIFECYCLE_TEST_PATHS, resolve_lifecycle_test_ids


def test_resolve_lifecycle_test_ids_by_path_suffix():
    catalog = [
        SimpleNamespace(
            id="id-ds",
            file_path="tests/datastore/test_create_datastore.py::test_create_datastore",
        ),
        SimpleNamespace(
            id="id-snap",
            file_path="tests/snapshot/test_snapshot_lifecycle.py::test_snapshot_lifecycle",
        ),
        SimpleNamespace(
            id="id-protect",
            file_path="tests/snapshot/test_protect_snapshot.py::test_protect_snapshot",
        ),
        SimpleNamespace(
            id="id-clone",
            file_path="tests/clone/test_thin_clone.py::test_thin_clone",
        ),
        SimpleNamespace(
            id="other",
            file_path="tests/plugin/test_add_storage_system.py::test_add",
        ),
    ]
    resolved = resolve_lifecycle_test_ids(catalog)
    assert resolved == {
        "create_datastore": "id-ds",
        "snapshot_lifecycle": "id-snap",
        "protect_snapshot": "id-protect",
        "thin_clone": "id-clone",
    }
    assert set(resolved) == set(LIFECYCLE_TEST_PATHS)


def test_resolve_lifecycle_test_ids_missing_raises():
    with pytest.raises(ValueError, match="missing lifecycle test"):
        resolve_lifecycle_test_ids([])


def test_lifecycle_run_create_schema():
    body = LifecycleRunCreate(
        cluster_id="c1",
        browser="chrome",
        headless=True,
        datastore_count=2,
        systems=[{"alias": "sys_a", "replica_pools": ["pool1"]}],
    )
    assert body.datastore_count == 2
    assert body.systems[0].alias == "sys_a"

    with pytest.raises(ValidationError):
        LifecycleRunCreate(
            cluster_id="c1",
            browser="chrome",
            datastore_count=1,
            systems=[],
        )
