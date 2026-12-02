# Plugin standalone lifecycle + dashboard orchestration

**Date:** 2026-12-02  
**Status:** Approved for implementation planning  
**Backlog scope:** Section A of `test-plans/ui-automation-backlog.md` (plugin standalone), plus dashboard Mode 1 / Mode 2 UX described below.  
**Deferred:** Plugin dashboard redesign, stretch/location-awareness, SRA CG, SRA stretch, refactoring existing scale/delete onto shared nav.

## Goal

Add independently runnable Selenium modules for the missing standalone plugin lifecycle actions, and extend the dashboard so operators can (1) run any one of those tests with run-scoped argument overrides, and (2) run a hands-off lifecycle from **create datastore** onward across multi-selected live storage systems with a datastore count split.

## Architecture

Two layers share the same pytest modules as the source of truth:

1. **Pytest modules** — one module per backlog action, sibling YAML, marks for catalog discovery. Runnable via CLI or dashboard.
2. **Dashboard orchestration**
   - **Mode 1:** select one test → form from YAML keys → run-scoped overrides → executor runs that module.
   - **Mode 2:** scrape registered storage systems from the live plugin → multi-select systems + datastore count → planner splits work → ordered per-datastore run of create → snapshot lifecycle → protect → thin clone.

Config merge: sibling YAML remains defaults on disk. The executor sets `CASE_CONFIG_OVERRIDE` to a temp file path; the `case_config` fixture deep-merges that override on top. Secrets stay in `.env` / cluster env injected by the executor. Sibling YAML is never rewritten by Mode 1.

```text
Dashboard Mode 1 ──► override JSON ──┐
                                     ├──► case_config merge ──► pytest module
Dashboard Mode 2 planner ──► N steps ┘
                                     ▲
Live plugin scrape (Mode 2 only) ────┘ system aliases / pools
```

## Pytest modules (standalone)

| Module | Marks | Behavior | Main YAML keys (non-secrets) |
| --- | --- | --- | --- |
| `tests/storage_system/test_add_storage_system.py` | `plugin`, `storage_system`, `topology("standalone")`, `regression` | Open plugin → Add Storage System → complete wizard → assert listed | `alias`, `management_ip`, `gateway_group`. Wizard username/password come from `.env` keys `PLUGIN_CLUSTER_USERNAME` / `PLUGIN_CLUSTER_PASSWORD` (fallback: cluster env already injected by the executor when a ready cluster is selected). |
| `tests/datastore/test_create_datastore.py` | `plugin`, `datastore`, `topology("standalone")`, `regression` | Create one VMFS datastore on a replica pool for a named storage system | `storage_system_alias`, `pool_name`, `datastore_name`, plus size/host fields as required by the live wizard. Mode 2 sets `pool_name` to the first **replica** pool discovered for that system. |
| `tests/snapshot/test_snapshot_lifecycle.py` | `plugin`, `snapshot`, `topology("standalone")`, `regression` | Create one snapshot → revert → delete | `datastore_name`, `snapshot.name` |
| `tests/snapshot/test_protect_snapshot.py` | `plugin`, `snapshot`, `topology("standalone")`, `regression` | Protect then unprotect one snapshot | `datastore_name`, `snapshot.name` |
| `tests/clone/test_thin_clone.py` | `plugin`, `clone`, `topology("standalone")`, `regression` | Thin-clone one snapshot to a new datastore name | `datastore_name`, `snapshot.name`, `clone.name`, `clone.target_pool_cell` |

Shared pieces:

- Register `storage_system` in `pytest.ini` markers.
- Extend `case_config` loading to merge `CASE_CONFIG_OVERRIDE` when set.
- Add `tests/plugin_nav.py` for Storage tree → datastore → Snapshots iframe. **New modules use it; existing scale/delete modules are left unchanged in this pass.**
- Reuse scale/delete XPath patterns only where the live UI still matches.

### Live lab XPath rule

All new selectors are captured from the plugin already deployed on vCenter **`10.64.0.250`** (datastores present). Implementation must log into that lab and pick XPaths from the real DOM/iframes. Scale-test XPaths are hints only.

## Dashboard Mode 1 — single test with args

1. User selects a ready cluster and one catalog test.
2. UI builds a form from that test’s sibling YAML keys (strings / numbers / bools; nested objects as nested fields).
3. On submit, API stores overrides on the test run, writes a temp override file under `storage/`, sets `CASE_CONFIG_OVERRIDE`, runs pytest for that node.
4. Sibling YAML on disk is never modified.
5. Secrets are not form fields.

## Dashboard Mode 2 — plugin lifecycle

**In scope steps (per datastore):**  
`create_datastore` → `snapshot_lifecycle` → `protect_snapshot` → `thin_clone`

**Explicitly out of this button:**  
`add_storage_system` (Mode 1 only), `delete_datastore` (leave resources).

Flow:

1. User selects a ready cluster and opens **Run plugin lifecycle**.
2. Backend runs a short **discovery** Selenium job against `VSPHERE_URL` (lab default `10.64.0.250`): open plugin, scrape each registered storage system’s **alias** and its **replica pool names** (skip erasure-coded pools for this pass). Return JSON like `[{ "alias": "...", "replica_pools": ["..."] }]`.
3. UI multi-selects from that live list and accepts datastore count `N` (`N >=` number of selected systems). Systems with an empty `replica_pools` list cannot be selected.
4. Planner: `base = N // len(systems)`, remainder distributed to the first systems so every selected system gets ≥1 datastore. For system alias `A` and local index `i`, generate `datastore_name=ds_lifecycle_<sanitized_alias>_<i>`, `snapshot.name=snap_lifecycle_<sanitized_alias>_<i>`, `clone.name=clone_lifecycle_<sanitized_alias>_<i>`, `pool_name=replica_pools[0]`, `clone.target_pool_cell=replica_pools[0]` (or a second replica pool when one exists).
5. Expand into an ordered run queue; each step is a normal `TestResult` with its own override payload so Results/logs stay per action.
6. Stop on first failure: failed step stays failed; remaining queued steps become `skipped`; earlier passes remain passed.

## Error handling

- Missing sibling YAML or empty required override fields → fail fast before Selenium (`require_str` / autouse).
- Mode 1: API validates override types/required keys against a schema derived from YAML defaults.
- Mode 2 discovery with zero systems → lifecycle controls disabled with a clear message; do not invent aliases.
- Mode 2 with `N <` selected system count → **reject** (never assign zero datastores to a selected system).
- Override temp files under `storage/` are removed when the run finishes (success or failure).

## Verification

- Unit: config merge for `CASE_CONFIG_OVERRIDE`, datastore split planner, discovery result parsing.
- Live smoke on `10.64.0.250`: Mode 1 each new module once; Mode 2 with two systems and small `N` (e.g. 2) after XPaths are captured.
- Catalog: after backend restart, five new modules appear with correct marks and `topology:standalone`.

## Out of scope

- Plugin dashboard redesign / alias / EC modules
- Stretch location-awareness and SRA suites
- Moving existing scale/delete tests onto `plugin_nav`
- Continue-on-fail for lifecycle runs
- Playwright or a formal page-object framework (stay on Selenium + helpers)
