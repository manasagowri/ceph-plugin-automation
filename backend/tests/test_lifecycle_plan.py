"""Tests for plugin lifecycle test planning."""

import pytest

from app.services.lab_plan import PlanError
from app.services.lifecycle_plan import plan_plugin_lifecycle

TEST_IDS = {
    "create_datastore": "id1",
    "snapshot_lifecycle": "id2",
    "protect_snapshot": "id3",
    "thin_clone": "id4",
}


def test_split_10_across_2():
    steps = plan_plugin_lifecycle(
        [
            {"alias": "Sys A", "replica_pools": ["p1"]},
            {"alias": "SysB", "replica_pools": ["p2"]},
        ],
        10,
        TEST_IDS,
    )
    assert len(steps) == 40
    assert steps[0].test_key == "create_datastore"
    assert steps[0].case_config_override["datastore_name"] == "ds_lifecycle_sys_a_0"
    assert steps[1].test_key == "snapshot_lifecycle"
    assert steps[1].case_config_override["snapshot"]["delete_after"] is False


def test_reject_n_lt_systems():
    with pytest.raises(PlanError):
        plan_plugin_lifecycle([{"alias": "a", "replica_pools": ["p"]}], 0, TEST_IDS)

    systems = [
        {"alias": "a", "replica_pools": ["p1"]},
        {"alias": "b", "replica_pools": ["p2"]},
    ]
    with pytest.raises(PlanError):
        plan_plugin_lifecycle(systems, 1, TEST_IDS)


def test_reject_empty_replica_pools():
    with pytest.raises(PlanError):
        plan_plugin_lifecycle([{"alias": "a", "replica_pools": []}], 1, TEST_IDS)


def test_thin_clone_uses_second_pool_when_present():
    steps = plan_plugin_lifecycle(
        [{"alias": "x", "replica_pools": ["pool_a", "pool_b"]}],
        1,
        TEST_IDS,
    )
    thin = [s for s in steps if s.test_key == "thin_clone"][0]
    assert thin.case_config_override["clone"]["target_pool_cell"] == "pool_b"


def test_thin_clone_uses_first_pool_when_only_one():
    steps = plan_plugin_lifecycle(
        [{"alias": "x", "replica_pools": ["only"]}],
        1,
        TEST_IDS,
    )
    thin = [s for s in steps if s.test_key == "thin_clone"][0]
    assert thin.case_config_override["clone"]["target_pool_cell"] == "only"


def test_thin_clone_snapshot_name_matches_lifecycle_snap():
    steps = plan_plugin_lifecycle(
        [{"alias": "Sys A", "replica_pools": ["p1"]}],
        1,
        TEST_IDS,
    )
    by_key = {s.test_key: s for s in steps}
    snap_name = by_key["snapshot_lifecycle"].case_config_override["snapshot"]["name"]
    protect_name = by_key["protect_snapshot"].case_config_override["snapshot"]["name"]
    thin_name = by_key["thin_clone"].case_config_override["snapshot"]["name"]
    assert snap_name == "snap_lifecycle_sys_a_0"
    assert protect_name == snap_name
    assert thin_name == snap_name