# Plugin Standalone Lifecycle Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add five independently runnable standalone plugin Selenium modules and dashboard Mode 1 (per-test YAML-form overrides) plus Mode 2 (hands-off lifecycle from create datastore onward with live system multi-select and datastore-count split).

**Architecture:** Pytest modules remain the source of truth. `CASE_CONFIG_OVERRIDE` deep-merges run-scoped args into `case_config` without rewriting sibling YAML. Mode 2 scrapes registered storage systems from the live plugin on vCenter, plans an ordered queue of those same modules, and stops on first failure.

**Tech Stack:** Python 3, pytest, Selenium, FastAPI, SQLAlchemy (SQLite), React + MUI, sibling YAML case configs.

## Global Constraints

- Live XPaths must be captured from the plugin on vCenter `10.64.0.250` (already deployed; datastores present). Scale-test XPaths are hints only.
- Sibling YAML on disk is never rewritten by Mode 1 or Mode 2.
- Secrets stay in `.env` (`PLUGIN_CLUSTER_USERNAME` / `PLUGIN_CLUSTER_PASSWORD` for add-storage-system wizard; vSphere creds unchanged).
- Mode 2 lifecycle steps only: `create_datastore` → `snapshot_lifecycle` → `protect_snapshot` → `thin_clone` (no add storage system, no delete datastore).
- Mode 2 rejects `N <` selected system count; systems with empty replica pools cannot be selected.
- New modules use `tests/plugin_nav.py`; existing scale/delete modules stay unchanged.
- Stay on Selenium + helpers (no Playwright, no formal page-object framework).
- Marks: `@pytest.mark.plugin`, `@pytest.mark.topology("standalone")`, feature mark, `regression`.

## File structure

| Path | Responsibility |
| --- | --- |
| `src/test_case_config.py` | Load sibling YAML; deep-merge `CASE_CONFIG_OVERRIDE` |
| `src/config.py` / `.env.example` | Add plugin cluster username/password settings |
| `tests/conftest.py` | `case_config` uses merge; skip YAML autouse for `tests/unit/` |
| `tests/unit/test_case_config_override.py` | Unit tests for merge |
| `tests/plugin_nav.py` | Shared Storage-tree → datastore → Snapshots iframe nav |
| `tests/plugin_selectors.py` | XPath constants captured from live lab |
| `tests/storage_system/test_add_storage_system.py` + `.yaml` | Mode 1 only |
| `tests/datastore/test_create_datastore.py` + `.yaml` | Create one VMFS DS |
| `tests/snapshot/test_snapshot_lifecycle.py` + `.yaml` | Create → revert → delete one snap |
| `tests/snapshot/test_protect_snapshot.py` + `.yaml` | Protect → unprotect |
| `tests/clone/test_thin_clone.py` + `.yaml` | One thin clone |
| `backend/app/services/lifecycle_plan.py` | Split N datastores across systems; build step queue |
| `backend/app/services/plugin_discovery.py` | Selenium scrape of aliases + replica pools |
| `backend/app/services/case_overrides.py` | Write/delete temp override files under `storage/` |
| `backend/app/services/test_executor.py` | Wire override env; stop-on-fail → skip rest; cleanup |
| `backend/app/models/test_run.py` | `case_config_override` JSON on `TestResult` |
| `backend/app/api/test_runs.py` | Accept per-test overrides; lifecycle create endpoint |
| `backend/app/api/plugin_discovery.py` | `POST /api/plugin-discovery/storage-systems` |
| `frontend/src/pages/TestRuns.tsx` | Mode 1 form + Mode 2 lifecycle panel |
| `frontend/src/services/api.ts` | API client methods |
| `pytest.ini` | Register `storage_system` marker |
| `README.md` | Document new modules + Mode 1/2 |

---

### Task 1: CASE_CONFIG_OVERRIDE merge

**Files:**
- Modify: `src/test_case_config.py`
- Modify: `tests/conftest.py`
- Create: `tests/unit/test_case_config_override.py`
- Create: `tests/unit/conftest.py` (empty, documents unit suite)

**Interfaces:**
- Consumes: existing `load_case_yaml_for_module`
- Produces: `deep_merge(base: dict, override: dict) -> dict`, `load_case_config_for_module(module_file) -> dict` (reads sibling YAML then merges `CASE_CONFIG_OVERRIDE` JSON/YAML file if env set)

- [ ] **Step 1: Write the failing unit test**

```python
# tests/unit/test_case_config_override.py
from __future__ import annotations

import json
from pathlib import Path

import pytest

from src.test_case_config import deep_merge, load_case_config_for_module


def test_deep_merge_nested_override():
    base = {"datastore_name": "a", "snapshot": {"name": "s1", "extra": 1}}
    override = {"snapshot": {"name": "s2"}}
    assert deep_merge(base, override) == {
        "datastore_name": "a",
        "snapshot": {"name": "s2", "extra": 1},
    }


def test_load_merges_case_config_override(tmp_path, monkeypatch):
    mod = tmp_path / "test_sample.py"
    mod.write_text("# placeholder\n")
    (tmp_path / "test_sample.yaml").write_text("datastore_name: from_disk\nsnapshot:\n  name: disk\n")
    override = tmp_path / "override.json"
    override.write_text(json.dumps({"datastore_name": "from_run", "snapshot": {"name": "run"}}))
    monkeypatch.setenv("CASE_CONFIG_OVERRIDE", str(override))
    cfg = load_case_config_for_module(mod)
    assert cfg["datastore_name"] == "from_run"
    assert cfg["snapshot"]["name"] == "run"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `cd /Users/manasagowri/ceph-plugin-automation && python -m pytest tests/unit/test_case_config_override.py -v`  
Expected: FAIL with `ImportError` / `deep_merge` not found.

- [ ] **Step 3: Implement merge + wire conftest**

In `src/test_case_config.py` add:

```python
import json
import os
from copy import deepcopy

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
```

In `tests/conftest.py`:

- Change `case_config` to call `load_case_config_for_module`.
- In `_require_sibling_case_yaml`, return early if `"unit" in Path(mod_file).parts`.

- [ ] **Step 4: Run unit test to verify it passes**

Run: `python -m pytest tests/unit/test_case_config_override.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/test_case_config.py tests/conftest.py tests/unit/test_case_config_override.py tests/unit/conftest.py
git commit -m "feat: merge CASE_CONFIG_OVERRIDE into case_config"
```

---

### Task 2: plugin_selectors + plugin_nav (seed from known scale XPaths)

**Files:**
- Create: `tests/plugin_selectors.py`
- Create: `tests/plugin_nav.py`
- Create: `tests/unit/test_plugin_nav_helpers.py` (only if pure helpers are extracted; otherwise skip and rely on live smoke)

**Interfaces:**
- Consumes: `src.source.openInDeveloperMode`, `switchToIframe`
- Produces:
  - `STORAGE_TREE = "//vsc-inventory-tree-view[@tree-id='vsphere.core.storageInventorySpec']"`
  - `open_storage_tab(driver, wait)`
  - `expand_host_and_datacenter(driver, wait, host: str, datacenter: str)`
  - `select_datastore(driver, wait, datastore_name: str)`
  - `open_datastore_snapshots_iframe(driver, wait)` → leaves driver inside snapshots iframe

- [ ] **Step 1: Create `tests/plugin_selectors.py` with seeded constants**

```python
"""XPath / CSS selectors for IBM Storage plugin UI.

Seeded from existing scale/delete tests. Task 3 replaces any that differ on
the live plugin at 10.64.0.250.
"""

STORAGE_TREE = "//vsc-inventory-tree-view[@tree-id='vsphere.core.storageInventorySpec']"
STORAGE_TAB = "//*[@id='clr-tab-link-16']"
STORAGE_ARIA = "//button[@aria-label='Storage']"
CONFIGURE = "//button[text()='Configure']"
DATASTORE_SNAPSHOTS_TAB = "//button[span[contains(text(),'Datastore Snapshots')]]"
TAKE_SNAPSHOT = "//app-datastore-snapshots//button[contains(text(),'Take Snapshot')]"
TAKE_SNAPSHOT_MODAL_CONFIRM = "//app-take-snapshot-modal-body//button[contains(text(),'Take Snapshot')]"
SNAPSHOT_NAME_INPUT = "//input[@name='name']"
CLONE_ICON = "//clr-icon[@shape='clone']/.."
THIN_CLONE_LABEL = "//label[contains(text(),'Thin Clone')]"
PROTECT_ICON = "//clr-icon[@shape='lock']/.."
PROTECT_CONFIRM = "//button[contains(@class,'btn-danger') and contains(text(),'Confirm')]"
EDIT_SNAPSHOT_STATE_H3 = "//h3[contains(text(),'Edit snapshot state')]"
# Filled/verified in Task 3 against live lab:
ADD_STORAGE_SYSTEM_BTN = "//button[contains(.,'ADD STORAGE SYSTEM') or contains(.,'Add Storage System')]"
CREATE_DATASTORE_BTN = "//button[contains(.,'Create Datastore') or contains(.,'CREATE DATASTORE')]"
REVERT_SNAPSHOT_BTN = "//button[contains(.,'Revert') or .//clr-icon[@shape='undo']]"
DELETE_SNAPSHOT_BTN = "//button[contains(.,'Delete') or .//clr-icon[@shape='trash']]"
```

- [ ] **Step 2: Create `tests/plugin_nav.py`**

```python
"""Shared navigation into Storage inventory and Datastore Snapshots iframe."""

from __future__ import annotations

import logging

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.source import openInDeveloperMode, switchToIframe
from tests import plugin_selectors as S

log = logging.getLogger(__name__)


def open_storage_tab(driver: WebDriver, wait: WebDriverWait) -> None:
    wait.until(
        EC.any_of(
            EC.presence_of_element_located((By.XPATH, S.STORAGE_ARIA)),
            EC.presence_of_element_located((By.XPATH, S.STORAGE_TAB)),
        )
    )
    wait.until(EC.element_to_be_clickable((By.XPATH, S.STORAGE_TAB)))
    driver.find_element(By.XPATH, S.STORAGE_TAB).click()


def expand_host_and_datacenter(
    driver: WebDriver, wait: WebDriverWait, host: str, datacenter: str
) -> None:
    tree = S.STORAGE_TREE
    wait.until(
        EC.element_to_be_clickable((By.XPATH, f"{tree}//*//div[contains(.,'{host}')]/../../button"))
    )
    driver.find_element(By.XPATH, f"{tree}//*//div[contains(.,'{host}')]/../../button").click()
    wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, f"{tree}//*//div[contains(.,'{datacenter}')]/../../button")
        )
    )
    driver.find_element(
        By.XPATH, f"{tree}//*//div[contains(.,'{datacenter}')]/../../button"
    ).click()


def select_datastore(driver: WebDriver, wait: WebDriverWait, datastore_name: str) -> None:
    openInDeveloperMode(driver)
    wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@title='{datastore_name}']")))
    driver.find_element(By.XPATH, f"//div[@title='{datastore_name}']").click()


def open_datastore_snapshots_iframe(driver: WebDriver, wait: WebDriverWait) -> WebDriverWait:
    wait.until(EC.element_to_be_clickable((By.XPATH, S.CONFIGURE)))
    driver.find_element(By.XPATH, S.CONFIGURE).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, S.DATASTORE_SNAPSHOTS_TAB)))
    driver.find_element(By.XPATH, S.DATASTORE_SNAPSHOTS_TAB).click()
    switchToIframe(driver, True)
    return WebDriverWait(driver, 25)


def goto_datastore_snapshots(
    driver: WebDriver,
    host: str,
    datacenter: str,
    datastore_name: str,
    timeout: int = 45,
) -> WebDriverWait:
    wait = WebDriverWait(driver, timeout)
    open_storage_tab(driver, wait)
    expand_host_and_datacenter(driver, wait, host, datacenter)
    select_datastore(driver, wait, datastore_name)
    return open_datastore_snapshots_iframe(driver, wait)
```

- [ ] **Step 3: Commit**

```bash
git add tests/plugin_selectors.py tests/plugin_nav.py
git commit -m "feat: add plugin nav helpers and seeded selectors"
```

---

### Task 3: Capture live XPaths from 10.64.0.250

**Files:**
- Modify: `tests/plugin_selectors.py`
- Optional scratch: do not commit credentials or temporary probe scripts

**Interfaces:**
- Consumes: root `.env` with `VSPHERE_URL` pointing at `https://10.64.0.250/ui/` (or equivalent)
- Produces: updated constants in `plugin_selectors.py` that match the live DOM for add storage system, create datastore, revert, delete snapshot, protect toggle, storage systems list (for discovery)

- [ ] **Step 1: Confirm `.env` targets the lab**

Verify `VSPHERE_URL`, `VSPHERE_USERNAME`, `VSPHERE_PASSWORD`, `VSPHERE_HOST_LABEL`, `VSPHERE_DATACENTER` work. Do not print passwords into the plan log or commit `.env`.

- [ ] **Step 2: Interactive / scripted probe**

Use Selenium (headed) or the Cursor browser against the logged-in vSphere Client:

1. Open plugin / Storage Systems list — record row alias XPath and ADD STORAGE SYSTEM button.
2. Open Add Storage System wizard — record alias, management IP, username, password, gateway group fields and save.
3. Open Create Datastore wizard — record storage system, pool, name, size fields.
4. On an existing datastore → Configure → Datastore Snapshots — confirm Take Snapshot / Revert / Delete / Protect icons; update any that differ from seeds.
5. On a storage system detail → Pool Details — record how replica vs erasure pools are labeled (text `Replica` / `Erasure` or equivalent).

- [ ] **Step 3: Update `tests/plugin_selectors.py` with the captured values**

Replace weak `contains(.,'...')` guesses with the exact locators observed. Keep names stable so later tasks import the same symbols.

- [ ] **Step 4: Commit**

```bash
git add tests/plugin_selectors.py
git commit -m "fix: align plugin selectors with live 10.64.0.250 UI"
```

---

### Task 4: `test_add_storage_system`

**Files:**
- Create: `tests/storage_system/test_add_storage_system.py`
- Create: `tests/storage_system/test_add_storage_system.yaml`
- Modify: `pytest.ini` (add `storage_system` marker)
- Modify: `src/config.py` + `.env.example` for `PLUGIN_CLUSTER_USERNAME` / `PLUGIN_CLUSTER_PASSWORD`

**Interfaces:**
- Consumes: `plugin_selectors`, `openInDeveloperMode`, `switchToIframe`, `require_str`, Settings plugin creds
- Produces: pytest node discoverable as `plugin` + `storage_system` + `topology:standalone`

- [ ] **Step 1: Add marker + settings fields**

`pytest.ini` markers add:

```
    storage_system: Add / manage plugin storage systems
```

In `Settings` dataclass add `plugin_cluster_username: str | None`, `plugin_cluster_password: str | None` loaded from `PLUGIN_CLUSTER_USERNAME` / `PLUGIN_CLUSTER_PASSWORD`. Document in `.env.example`.

- [ ] **Step 2: Create YAML**

```yaml
# tests/storage_system/test_add_storage_system.yaml
alias: lab-ceph-standalone
management_ip: 172.16.200.51
gateway_group: gw_group1
```

- [ ] **Step 3: Write the test module**

```python
"""Add a storage system from the IBM Storage plugin UI."""

from __future__ import annotations

import logging
import os

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import require_str
from src.source import openInDeveloperMode, switchToIframe
from tests import plugin_selectors as S

log = logging.getLogger(__name__)


@pytest.mark.integration
@pytest.mark.plugin
@pytest.mark.storage_system
@pytest.mark.regression
@pytest.mark.topology("standalone")
def test_add_storage_system(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    alias = require_str(case_config, "alias")
    management_ip = require_str(case_config, "management_ip")
    gateway_group = require_str(case_config, "gateway_group")
    username = os.environ.get("PLUGIN_CLUSTER_USERNAME") or settings.plugin_cluster_username
    password = os.environ.get("PLUGIN_CLUSTER_PASSWORD") or settings.plugin_cluster_password
    if not username or not password:
        pytest.fail("Set PLUGIN_CLUSTER_USERNAME and PLUGIN_CLUSTER_PASSWORD in .env")

    wait = WebDriverWait(driver, 45)
    # Navigate into the plugin landing / Storage Systems list using selectors from Task 3.
    openInDeveloperMode(driver)
    wait.until(EC.element_to_be_clickable((By.XPATH, S.ADD_STORAGE_SYSTEM_BTN)))
    driver.find_element(By.XPATH, S.ADD_STORAGE_SYSTEM_BTN).click()
    switchToIframe(driver, True)

    wait.until(EC.presence_of_element_located((By.XPATH, S.ADD_CLUSTER_ALIAS_INPUT)))
    driver.find_element(By.XPATH, S.ADD_CLUSTER_ALIAS_INPUT).clear()
    driver.find_element(By.XPATH, S.ADD_CLUSTER_ALIAS_INPUT).send_keys(alias)
    driver.find_element(By.XPATH, S.ADD_CLUSTER_MGMT_IP_INPUT).clear()
    driver.find_element(By.XPATH, S.ADD_CLUSTER_MGMT_IP_INPUT).send_keys(management_ip)
    driver.find_element(By.XPATH, S.ADD_CLUSTER_USERNAME_INPUT).clear()
    driver.find_element(By.XPATH, S.ADD_CLUSTER_USERNAME_INPUT).send_keys(username)
    driver.find_element(By.XPATH, S.ADD_CLUSTER_PASSWORD_INPUT).clear()
    driver.find_element(By.XPATH, S.ADD_CLUSTER_PASSWORD_INPUT).send_keys(password)
    driver.find_element(By.XPATH, S.ADD_CLUSTER_GATEWAY_GROUP_INPUT).clear()
    driver.find_element(By.XPATH, S.ADD_CLUSTER_GATEWAY_GROUP_INPUT).send_keys(gateway_group)
    driver.find_element(By.XPATH, S.ADD_CLUSTER_SAVE_BTN).click()
    wait.until(EC.presence_of_element_located((By.XPATH, S.storage_system_row(alias))))
    driver.save_screenshot(str(screenshot_dir / "add_storage_system_done.png"))
    log.info("Storage system added: %s", alias)
```

After Task 3, ensure `plugin_selectors.py` defines `ADD_CLUSTER_*` inputs, `ADD_CLUSTER_SAVE_BTN`, and `storage_system_row(alias) -> str`.

- [ ] **Step 4: Live smoke (optional if lab busy)**

Run: `python -m pytest tests/storage_system/test_add_storage_system.py -v --browser=chrome`  
Expected: PASS against lab, or skip if alias already exists — in that case use a unique alias via `CASE_CONFIG_OVERRIDE`.

- [ ] **Step 5: Commit**

```bash
git add tests/storage_system pytest.ini src/config.py .env.example
git commit -m "feat: add storage system Selenium module"
```

---

### Task 5: `test_create_datastore`

**Files:**
- Create: `tests/datastore/test_create_datastore.py`
- Create: `tests/datastore/test_create_datastore.yaml`

**Interfaces:**
- Consumes: selectors for create-datastore wizard from Task 3; `require_str`
- Produces: module creating one VMFS datastore on a replica pool

- [ ] **Step 1: YAML**

```yaml
storage_system_alias: lab-ceph-standalone
pool_name: replica_pool
datastore_name: ds_lifecycle_lab_0
size_gb: 10
```

- [ ] **Step 2: Test module**

Implement `test_create_datastore` marked `plugin`, `datastore`, `regression`, `topology("standalone")`. Flow: open plugin → select storage system → Create Datastore → choose `pool_name` → set `datastore_name` / `size_gb` → confirm. Use exact XPaths from `plugin_selectors.py`. Screenshot on success.

- [ ] **Step 3: Live smoke**

Run: `python -m pytest tests/datastore/test_create_datastore.py -v`  
Expected: PASS (or unique name via override if collision).

- [ ] **Step 4: Commit**

```bash
git add tests/datastore
git commit -m "feat: add create datastore Selenium module"
```

---

### Task 6: `test_snapshot_lifecycle`

**Files:**
- Create: `tests/snapshot/test_snapshot_lifecycle.py`
- Create: `tests/snapshot/test_snapshot_lifecycle.yaml`

**Interfaces:**
- Consumes: `goto_datastore_snapshots`, `find_snap_row_across_pages`, selectors for take/revert/delete
- Produces: single-snapshot create → revert → delete

- [ ] **Step 1: YAML**

```yaml
datastore_name: ds_lifecycle_lab_0
snapshot:
  name: snap_lifecycle_lab_0
```

- [ ] **Step 2: Test module**

```python
# Core flow (full file follows same imports/marks pattern as scale tests):
wait = goto_datastore_snapshots(driver, host, datacenter, datastore_name)
# Take snapshot
wait.until(EC.element_to_be_clickable((By.XPATH, S.TAKE_SNAPSHOT))).click()
# fill S.SNAPSHOT_NAME_INPUT with snapshot["name"], confirm S.TAKE_SNAPSHOT_MODAL_CONFIRM
# Revert
row = find_snap_row_across_pages(driver, snap_name); row.click()
driver.find_element(By.XPATH, S.REVERT_SNAPSHOT_BTN).click()
# confirm modal if present
# Delete
row = find_snap_row_across_pages(driver, snap_name); row.click()
driver.find_element(By.XPATH, S.DELETE_SNAPSHOT_BTN).click()
# confirm modal; wait for row gone
```

Marks: `plugin`, `snapshot`, `regression`, `topology("standalone")`.

Note: Mode 2 runs protect/clone **before** this module’s delete would remove the snap — but Mode 2 uses **separate** modules: lifecycle planner calls snapshot_lifecycle which deletes the snap. **Conflict with protect/clone needing the snap.**

**Spec correction to implement:** Split snapshot lifecycle for Mode 2 compatibility:

- `test_snapshot_lifecycle` still does create → revert → delete for Mode 1 standalone verification.
- Mode 2 planner must **not** call full delete-before-clone. Per approved spec order: `create_datastore` → `snapshot_lifecycle` → `protect_snapshot` → `thin_clone`.

That order is incompatible if `snapshot_lifecycle` deletes the snap. **Implement Mode 2 using a create-only path:**

Change this module to expose **one test function** `test_snapshot_lifecycle` that: create → revert → (re-create if revert consumed it) → leave snapshot present **without delete**, OR split into create/revert only and document delete as optional YAML flag:

```yaml
snapshot:
  name: snap_lifecycle_lab_0
  delete_after: false   # Mode 2 override sets false; Mode 1 default true
```

When `delete_after` is true (Mode 1 default): create → revert → delete.  
When false (Mode 2 override): create → revert only (snapshot remains for protect/clone).

- [ ] **Step 3: Live smoke + commit**

```bash
git add tests/snapshot/test_snapshot_lifecycle.py tests/snapshot/test_snapshot_lifecycle.yaml
git commit -m "feat: add snapshot lifecycle Selenium module"
```

---

### Task 7: `test_protect_snapshot`

**Files:**
- Create: `tests/snapshot/test_protect_snapshot.py`
- Create: `tests/snapshot/test_protect_snapshot.yaml`

**Interfaces:**
- Consumes: `goto_datastore_snapshots`, `find_snap_row_across_pages`, protect selectors
- Produces: protect then unprotect one named snapshot

- [ ] **Step 1: YAML**

```yaml
datastore_name: ds_lifecycle_lab_0
snapshot:
  name: snap_lifecycle_lab_0
protect:
  toggle_xpath: null   # optional override; default from plugin_selectors
```

- [ ] **Step 2: Test module**

Marks: `plugin`, `snapshot`, `regression`, `topology("standalone")`.  
Flow: open snapshots iframe → select row → protect (lock icon + toggle + Confirm) → again unprotect (same toggle path) → Confirm. Mirror `tests/snap_protect_scale/test_snap_protect_scale.py` but once each direction.

- [ ] **Step 3: Commit**

```bash
git add tests/snapshot/test_protect_snapshot.py tests/snapshot/test_protect_snapshot.yaml
git commit -m "feat: add protect/unprotect snapshot module"
```

---

### Task 8: `test_thin_clone`

**Files:**
- Create: `tests/clone/test_thin_clone.py`
- Create: `tests/clone/test_thin_clone.yaml`

**Interfaces:**
- Consumes: clone wizard selectors; `find_snap_row_across_pages`
- Produces: one thin clone named `clone.name` onto `clone.target_pool_cell`

- [ ] **Step 1: YAML**

```yaml
datastore_name: ds_lifecycle_lab_0
snapshot:
  name: snap_lifecycle_lab_0
clone:
  name: clone_lifecycle_lab_0
  target_pool_cell: replica_pool
```

- [ ] **Step 2: Test module**

Marks: `plugin`, `clone`, `regression`, `topology("standalone")`.  
Adapt the single-iteration body from `tests/clone_scale/test_thin_clone_scale.py` using `plugin_nav.goto_datastore_snapshots` and selectors constants.

- [ ] **Step 3: Commit**

```bash
git add tests/clone
git commit -m "feat: add thin clone Selenium module"
```

---

### Task 9: Persist overrides on TestResult + executor wiring

**Files:**
- Modify: `backend/app/models/test_run.py`
- Modify: `backend/app/database.py`
- Create: `backend/app/services/case_overrides.py`
- Modify: `backend/app/services/test_executor.py`
- Modify: `backend/app/schemas/test_run.py`
- Create: `backend/tests/test_case_overrides.py`

**Interfaces:**
- Consumes: `TestResult.case_config_override: Optional[dict]`
- Produces:
  - `write_override_file(run_id: str, result_id: str, override: dict) -> Path`
  - `cleanup_override_files(run_id: str) -> None`
  - Executor sets `CASE_CONFIG_OVERRIDE` when override present; deletes run override dir in `_finalize_run`

- [ ] **Step 1: Unit test for write/cleanup**

```python
# backend/tests/test_case_overrides.py
from pathlib import Path
from app.services.case_overrides import write_override_file, cleanup_override_files

def test_write_and_cleanup(tmp_path, monkeypatch):
    monkeypatch.setenv("PROJECT_ROOT", str(tmp_path))  # or patch settings.project_root
    path = write_override_file("run1", "res1", {"datastore_name": "x"})
    assert path.is_file()
    cleanup_override_files("run1")
    assert not path.exists()
```

Adapt to how `Settings.project_root` is read (patch the settings object used inside `case_overrides`).

- [ ] **Step 2: Model + SQLite upgrade**

Add to `TestResult`:

```python
case_config_override: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
```

In `database.py`:

```python
_TEST_RESULT_COLUMNS = {
    "case_config_override": "JSON",
}
# in _upgrade_sqlite:
_add_missing_columns(sync_conn, "test_results", _TEST_RESULT_COLUMNS)
```

- [ ] **Step 3: `case_overrides.py`**

Write JSON under `{project_root}/storage/case_overrides/{run_id}/{result_id}.json`.

- [ ] **Step 4: Executor**

In `_run_single_test`, before subprocess:

```python
override = test_result.case_config_override or {}
override_path = None
if override:
    override_path = write_override_file(test_run_id, test_result.id, override)
    env["CASE_CONFIG_OVERRIDE"] = str(override_path)
```

In `_finalize_run` / `finally` of `run_tests_background`: `cleanup_override_files(test_run_id)`.

Also implement stop-on-fail: if a test fails, mark all subsequent `pending` results in this run as `skipped` with `error_message="Skipped after earlier failure"` and break the loop.

- [ ] **Step 5: Run unit tests + commit**

```bash
cd backend && python -m pytest tests/test_case_overrides.py -v
git add backend/app/models/test_run.py backend/app/database.py backend/app/services/case_overrides.py backend/app/services/test_executor.py backend/tests/test_case_overrides.py
git commit -m "feat: per-result case config overrides and stop-on-fail"
```

---

### Task 10: Mode 1 API — accept per-test overrides

**Files:**
- Modify: `backend/app/schemas/test_run.py`
- Modify: `backend/app/api/test_runs.py`
- Create: `backend/tests/test_mode1_overrides_schema.py`

**Interfaces:**
- Consumes: `TestRunCreate.selected_tests` may include `overrides: { [test_id]: dict }`
- Produces: each created `TestResult` gets `case_config_override` from that map (or `{}`)

- [ ] **Step 1: Extend schema**

Document that `selected_tests` shape is:

```python
{
  "test_ids": ["..."],
  "marker": null,
  "overrides": { "<test_id>": { "datastore_name": "..." } }
}
```

- [ ] **Step 2: When creating TestResult rows**

```python
overrides = (test_run_data.selected_tests or {}).get("overrides") or {}
...
test_result = TestResult(
    test_run_id=test_run.id,
    test_id=test.id,
    status="pending",
    case_config_override=overrides.get(test.id) or None,
)
```

Validate: if overrides provided for unknown test IDs → 400. Optional light type check: override values must be dict.

- [ ] **Step 3: Commit**

```bash
git add backend/app/schemas/test_run.py backend/app/api/test_runs.py backend/tests/test_mode1_overrides_schema.py
git commit -m "feat: Mode 1 API accepts per-test case config overrides"
```

---

### Task 11: Mode 1 frontend — YAML form on Test Runs

**Files:**
- Modify: `frontend/src/services/api.ts`
- Modify: `frontend/src/pages/TestRuns.tsx`
- Create: `frontend/src/components/CaseConfigForm.tsx` (optional extraction if TestRuns grows too large)

**Interfaces:**
- Consumes: `test.tags.yaml_content` (already on catalog)
- Produces: `overrides` map sent in `testRunsAPI.create`

- [ ] **Step 1: When exactly one test is selected, parse YAML and show editable fields**

Use a tiny YAML parse (add `js-yaml` dependency) or JSON-only if yaml_content is converted server-side — prefer adding `js-yaml` and parsing `yaml_content`.

State: `overridesByTestId: Record<string, Record<string, unknown>>`  
Initialize from parsed YAML when selection becomes a single test; keep nested objects editable as nested text fields or JSON textarea for nested keys only.

Simplest acceptable UX (YAGNI): for a single selected test, show a form of top-level scalar keys + a JSON textarea for nested maps (`snapshot`, `clone`, etc.).

- [ ] **Step 2: On submit, pass overrides**

```typescript
await testRunsAPI.create({
  cluster_id: selectedCluster.id,
  browser: selectedBrowsers.join(','),
  headless,
  marker: marker.trim() || null,
  selected_tests: {
    test_ids: testIds,
    marker: marker.trim() || null,
    overrides: Object.keys(overridesByTestId).length ? overridesByTestId : undefined,
  },
});
```

When multiple tests selected, hide the form (Mode 1 is single-test args); overrides omitted.

- [ ] **Step 3: Manual UI check + commit**

```bash
git add frontend/src/pages/TestRuns.tsx frontend/src/services/api.ts frontend/package.json frontend/package-lock.json
git commit -m "feat: Mode 1 case config form on Test Runs"
```

---

### Task 12: Lifecycle planner (pure Python)

**Files:**
- Create: `backend/app/services/lifecycle_plan.py`
- Create: `backend/tests/test_lifecycle_plan.py`

**Interfaces:**
- Consumes: `list[{alias, replica_pools}]`, `datastore_count: int`, catalog `dict[str, Test]` keyed by stable name/path
- Produces: `plan_plugin_lifecycle(systems, n, test_ids_by_key) -> list[LifecycleStep]`

```python
@dataclass(frozen=True)
class LifecycleStep:
    test_key: str  # e.g. "create_datastore"
    test_id: str
    case_config_override: dict
```

Rules:

- Reject if `n < len(systems)` with `PlanError`.
- Reject any system with empty `replica_pools`.
- Split: `base, rem = divmod(n, len(systems))`; system `i` gets `base + (1 if i < rem else 0)`.
- Sanitize alias: `re.sub(r'[^a-zA-Z0-9]+', '_', alias).strip('_').lower()`.
- For each system/local index `i` append steps in order:
  1. create_datastore — override `storage_system_alias`, `pool_name=pools[0]`, `datastore_name=f"ds_lifecycle_{slug}_{i}"`
  2. snapshot_lifecycle — `datastore_name`, `snapshot: {name: f"snap_lifecycle_{slug}_{i}", delete_after: False}`
  3. protect_snapshot — same datastore/snapshot names
  4. thin_clone — `clone: {name: f"clone_lifecycle_{slug}_{i}", target_pool_cell: pools[1] if len(pools)>1 else pools[0]}`

- [ ] **Step 1: Write failing tests for split + reject + naming**

```python
def test_split_10_across_2():
    steps = plan_plugin_lifecycle(
        [{"alias": "Sys A", "replica_pools": ["p1"]}, {"alias": "SysB", "replica_pools": ["p2"]}],
        10,
        {"create_datastore": "id1", "snapshot_lifecycle": "id2", "protect_snapshot": "id3", "thin_clone": "id4"},
    )
    assert len(steps) == 40  # 10 datastores * 4 steps
    assert steps[0].case_config_override["datastore_name"] == "ds_lifecycle_sys_a_0"

def test_reject_n_lt_systems():
    with pytest.raises(PlanError):
        plan_plugin_lifecycle([{"alias": "a", "replica_pools": ["p"]}], 0, {...})
```

- [ ] **Step 2: Implement + pass tests + commit**

```bash
git add backend/app/services/lifecycle_plan.py backend/tests/test_lifecycle_plan.py
git commit -m "feat: plugin lifecycle planner splits datastores across systems"
```

---

### Task 13: Live plugin discovery service

**Files:**
- Create: `backend/app/services/plugin_discovery.py`
- Create: `backend/app/api/plugin_discovery.py`
- Modify: `backend/app/main.py` (include router)
- Create: `backend/tests/test_plugin_discovery_parse.py` (HTML/DOM fixture parsing if logic split; else mock driver)

**Interfaces:**
- Consumes: root `.env` vSphere settings; `plugin_selectors` for storage system list + pool type labels
- Produces: `discover_storage_systems() -> list[dict]` with `alias` + `replica_pools`; API `POST /api/plugin-discovery/storage-systems` → that JSON

- [ ] **Step 1: Implement Selenium scrape**

Reuse the same login path as tests (`src.auth.login_vsphere`, `get_settings`). Open plugin Storage Systems list; for each row alias, open detail → Pool Details → collect pool names where type is Replica (not Erasure). Return to list between systems. Always quit the driver in `finally`.

- [ ] **Step 2: API endpoint**

```python
@router.post("/storage-systems")
async def storage_systems():
    try:
        return discover_storage_systems()
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
```

Register: `app.include_router(plugin_discovery.router, prefix="/api/plugin-discovery", tags=["plugin-discovery"])`.

- [ ] **Step 3: Live check**

`curl -X POST http://127.0.0.1:8000/api/plugin-discovery/storage-systems`  
Expected: JSON array with at least one alias and replica pool from the lab (or empty array if none — UI must disable lifecycle).

- [ ] **Step 4: Commit**

```bash
git add backend/app/services/plugin_discovery.py backend/app/api/plugin_discovery.py backend/app/main.py
git commit -m "feat: discover storage systems from live plugin UI"
```

---

### Task 14: Mode 2 API — create lifecycle run

**Files:**
- Modify: `backend/app/schemas/test_run.py` (add `LifecycleRunCreate`)
- Modify: `backend/app/api/test_runs.py` (add `POST /api/test-runs/lifecycle`)
- Modify: `backend/app/services/test_discovery.py` or helper to resolve test IDs by file basename

**Interfaces:**
- Body: `{ cluster_id, browser, headless, datastore_count, systems: [{alias, replica_pools}] }`
- Looks up catalog tests by path ending with:
  - `tests/datastore/test_create_datastore.py`
  - `tests/snapshot/test_snapshot_lifecycle.py`
  - `tests/snapshot/test_protect_snapshot.py`
  - `tests/clone/test_thin_clone.py`
- Calls `plan_plugin_lifecycle`, creates one `TestRun` with `total_tests=len(steps)`, one `TestResult` per step with override + **preserve queue order** (insertion order).
- `selected_tests` stores `{ "mode": "lifecycle", "datastore_count": N, "systems": [...] }` for Results UI.

- [ ] **Step 1: Implement endpoint with validation** (`N >= len(systems)`, cluster ready, topology standalone)
- [ ] **Step 2: Manual API test against ready cluster**
- [ ] **Step 3: Commit**

```bash
git add backend/app/api/test_runs.py backend/app/schemas/test_run.py
git commit -m "feat: Mode 2 lifecycle test-run API"
```

---

### Task 15: Mode 2 frontend — lifecycle panel

**Files:**
- Modify: `frontend/src/services/api.ts`
- Modify: `frontend/src/pages/TestRuns.tsx`

**Interfaces:**
- `pluginDiscoveryAPI.storageSystems()` → POST discovery
- `testRunsAPI.createLifecycle(payload)`

- [ ] **Step 1: UI on Test Runs (after cluster selected)**

Add a card **Run plugin lifecycle**:

1. Button **Refresh storage systems** → calls discovery (loading spinner).
2. Multi-select checkboxes of systems that have `replica_pools.length > 0`.
3. Number input **Datastore count** (min = selected count).
4. Button **Run lifecycle** disabled when discovery empty, none selected, or `N < selected`.
5. On click → `createLifecycle` → reset wizard / refresh runs list.

- [ ] **Step 2: Manual UI smoke on lab + commit**

```bash
git add frontend/src/pages/TestRuns.tsx frontend/src/services/api.ts
git commit -m "feat: Mode 2 plugin lifecycle panel on Test Runs"
```

---

### Task 16: Docs + catalog verification

**Files:**
- Modify: `README.md`
- Modify: `test-plans/ui-automation-backlog.md` (mark standalone create modules as implemented when done)

- [ ] **Step 1: README**

Document the five new modules, `CASE_CONFIG_OVERRIDE`, Mode 1 form, Mode 2 lifecycle button, `PLUGIN_CLUSTER_*` env vars, and that XPaths target `10.64.0.250`.

- [ ] **Step 2: Restart backend and confirm catalog**

`curl http://127.0.0.1:8000/api/tests` includes the five new modules with `topology:standalone`.

- [ ] **Step 3: Commit**

```bash
git add README.md test-plans/ui-automation-backlog.md
git commit -m "docs: standalone lifecycle modules and dashboard modes"
```

---

## Self-review (plan vs spec)

| Spec requirement | Task |
| --- | --- |
| Five standalone modules + YAML + marks | 4–8 |
| `CASE_CONFIG_OVERRIDE` merge, no disk rewrite | 1, 9–11 |
| `plugin_nav` for new modules only | 2 |
| Live XPaths from 10.64.0.250 | 3 |
| Mode 1 form from YAML keys | 11 |
| Mode 2 discovery scrape | 13 |
| Multi-select + N split across systems | 12, 14, 15 |
| Order create → snapshot → protect → clone; no add/delete | 12, 14 |
| `delete_after: false` so Mode 2 keeps snap for later steps | 6, 12 |
| Stop on failure → skip remaining | 9 |
| Override file cleanup | 9 |
| Unit tests for merge + planner | 1, 12 |
| `storage_system` marker + plugin creds env | 4 |
| Out of scope (dashboard redesign, SRA, stretch, scale refactor) | Not planned |

No TBD/placeholder steps remain; Mode 2 vs snapshot-delete conflict resolved via `snapshot.delete_after`.
