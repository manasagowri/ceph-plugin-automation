# Plugin and SRA UI automation backlog

The runner discovers any `tests/<feature>/test_<name>.py` that has a sibling YAML file and pytest marks. Add a module here and it shows up in the catalog on the next backend start. Do not add a module until the dashboard can produce the topology that module requires.

Every module needs:

- `@pytest.mark.plugin` or `@pytest.mark.sra_mirroring` or `@pytest.mark.sra_stretch`
- `@pytest.mark.topology("standalone" | "mirrored" | "cg_mirrored" | "stretch")`
- a feature mark such as `snapshot`, `clone`, or `datastore`
- `case_config` for names and indexes that are not secrets

## Plugin, standalone

| Module | What it covers |
| --- | --- |
| `tests/storage_system/test_add_storage_system.py` | **Implemented** — Add a storage system from the IBM Storage menu (Mode 1) |
| `tests/datastore/test_create_datastore.py` | **Implemented** — Create a VMFS datastore on a replica pool |
| `tests/snapshot/test_snapshot_lifecycle.py` | **Implemented** — Create, delete, and revert one snapshot |
| `tests/clone/test_thin_clone.py` | **Implemented** — Create one thin clone |
| `tests/snapshot/test_protect_snapshot.py` | **Implemented** — Protect and unprotect one snapshot |
| `tests/delete_datastore/test_delete_datastore.py` | Already implemented |
| `tests/snapshot_scale`, `tests/clone_scale`, `tests/snap_protect_scale`, `tests/datastore_scale` | Already implemented. Keep the `standalone` topology mark and update XPaths when the dashboard layout changes |

## Plugin dashboard

Cases are in `test-plans/plugin-dashboard-redesign-test-plan.md`.

- `tests/dashboard/test_left_nav.py`
- `tests/dashboard/test_overview_tab.py`
- `tests/dashboard/test_recovery_tab.py`
- `tests/dashboard/test_pool_details_tab.py`
- `tests/dashboard/test_plugin_details.py`
- `tests/alias/test_add_cluster_alias.py`
- `tests/alias/test_edit_cluster_alias.py`
- `tests/alias/test_upgrade_alias.py`
- `tests/ec_pool/test_create_datastore_ec.py`
- `tests/ec_pool/test_ec_datastore_lifecycle.py`

## Plugin, stretch

Cases are in `test-plans/location-awareness-test-plan.md`. Mark these `topology("stretch")`.

| Module | What it covers |
| --- | --- |
| `tests/location/test_add_cluster_location.py` | **Implemented** — Set a location while adding a cluster (UI + Ceph gateway list) |
| `tests/location/test_edit_cluster_location.py` | **Implemented** — Change / clear location on an existing cluster |
| `tests/location/test_create_stretched_datastore.py` | **Implemented** — Create a stretched datastore that inherits location (namespace tags) |
| `tests/location/test_stretched_datastore_lifecycle.py` | **Implemented** — Snapshot and delete that datastore; namespaces removed |
| `tests/location/test_create_datastore_no_location.py` | **Implemented** — Ordinary datastore when the cluster has no location |

ESXi mount checks at site-a/site-b are deferred.

## SRA, consistency-group mirror

Cases are in `test-plans/sra-consistency-group-test-plan.md`. Mark these `sra_mirroring` and `topology("cg_mirrored")`.

- Planned failover and reprotect for each site's group
- Unplanned failover after a site is lost
- Test failover and cleanup
- Add a datastore to a group and remove it again
- Fail over a standalone mirrored datastore without touching the groups

## SRA, stretch

Mark these `sra_stretch` and `topology("stretch")`. No modules exist yet.

- Site failure
- Rebalance back to the recovered site
