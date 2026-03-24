# ceph-plugin-automation

Selenium tests against the vSphere Client **IBM Storage** / **Datastore Snapshots** plugin (shadow DOM + sandbox iframe).

## Setup

```bash
python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
# Edit .env with VSPHERE_URL, credentials, host label, default datacenter
```

## Per-test YAML configuration

Each test module `test_<name>.py` has a sibling **`test_<name>.yaml`** with the same basename. That file is loaded automatically when the test runs:

- An **autouse** fixture fails fast if the YAML is missing.
- Tests receive the parsed dict via the **`case_config`** fixture (add `case_config` to the test function parameters).

Secrets and shared URLs stay in **`.env`** (`src/config.py`). Case-specific values (datastore name, snapshot index ranges, clone targets, etc.) belong in the YAML next to the test.

| Module | Config file |
|--------|-------------|
| `tests/delete_datastore/test_delete_datastore.py` | `test_delete_datastore.yaml` |
| `tests/snapshot_scale/test_snapshot_scale.py` | `test_snapshot_scale.yaml` |
| `tests/clone_scale/test_thin_clone_scale.py` | `test_thin_clone_scale.yaml` |
| `tests/snap_protect_scale/test_snap_protect_scale.py` | `test_snap_protect_scale.yaml` |
| `tests/datastore_scale/test_datastore_delete_scale.py` | `test_datastore_delete_scale.yaml` |

Helpers for common keys live in **`src/case_fields.py`**.

### Snapshot indices

Under `snapshot`, use either:

- **`index_start`** and **`index_end`** — same semantics as Python `range(index_start, index_end)` (end exclusive), with names `"{name_prefix}{i}"`, or  
- **`count`** with optional **`index_start`** (default `1`) — creates `count` snapshots starting at that index.

## Run

```bash
pytest tests/delete_datastore/test_delete_datastore.py -v
pytest tests/snapshot_scale/test_snapshot_scale.py -v -m headless
```

- Set `VSPHERE_HEADLESS=1` in `.env` to run all tests headless, or use `-m headless` on modules that declare the marker.

## Layout

| Path | Purpose |
|------|---------|
| `src/config.py` | Environment-backed settings |
| `src/case_fields.py` | Read/validate keys from case YAML |
| `src/test_case_config.py` | Load sibling YAML for a test module |
| `src/auth.py` | vSphere login |
| `src/source.py` | Developer mode URL + plugin iframe switching |
| `tests/conftest.py` | Chrome, `vsphere_driver`, `case_config`, YAML autouse check |
| `conf/sample_vmware_config.yaml` | Sample infra (not wired into tests) |

## Plugin iframe contexts

`src/source.py` defines `PluginIframeContext` for different `plugin-iframe` locations. Legacy `switchToIframe(driver, True)` uses the modal dialog host; `False` uses the Datastore Snapshots class selector. If a flow breaks after UI changes, try `switch_to_plugin_iframe(..., context=PluginIframeContext.GENERIC)`.
