"""XPath / CSS selectors for IBM Storage plugin UI.

Captured / refined against live vSphere at 10.64.0.250 (Task 3).
clr-tab-link-* ids are session-unstable; prefer aria-label for Storage.
"""

from __future__ import annotations

# ── Inventory chrome ──────────────────────────────────────────────────────────
STORAGE_TREE = "//vsc-inventory-tree-view[@tree-id='vsphere.core.storageInventorySpec']"
# Live lab: aria-label is stable; numeric clr-tab-link-* ids shift across sessions.
STORAGE_TAB = "//button[@aria-label='Storage']"
STORAGE_ARIA = "//button[@aria-label='Storage']"
CONFIGURE = "//button[text()='Configure']"

# Plugin shell (Menu → IBM Storage Ceph)
PRODUCT_MENU_BTN = "//button[contains(@aria-label,'Menu')]"
IBM_STORAGE_CEPH_MENU = "//a[normalize-space()='IBM Storage Ceph']"

# ── Datastore Snapshots (plugin iframe; seeds verified on prior scale runs) ───
DATASTORE_SNAPSHOTS_TAB = "//button[span[contains(text(),'Datastore Snapshots')]]"
# Also matched live as plain text node when span wrapper differs:
DATASTORE_SNAPSHOTS_TAB_LOOSE = "//*[contains(text(),'Datastore Snapshots')]"
TAKE_SNAPSHOT = "//app-datastore-snapshots//button[contains(text(),'Take Snapshot')]"
TAKE_SNAPSHOT_MODAL_CONFIRM = "//app-take-snapshot-modal-body//button[contains(text(),'Take Snapshot')]"
SNAPSHOT_NAME_INPUT = "//input[@name='name']"
CLONE_ICON = "//clr-icon[@shape='clone']/.."
THIN_CLONE_LABEL = "//label[contains(text(),'Thin Clone')]"
PROTECT_ICON = "//clr-icon[@shape='lock']/.."
PROTECT_CONFIRM = "//button[contains(@class,'btn-danger') and contains(text(),'Confirm')]"
EDIT_SNAPSHOT_STATE_H3 = "//h3[contains(text(),'Edit snapshot state')]"
REVERT_SNAPSHOT_BTN = "//clr-icon[@shape='undo']/.."
DELETE_SNAPSHOT_BTN = "//clr-icon[@shape='trash']/.."
# Actions → IBM Storage Ceph → Take Snapshot (outer chrome, not iframe grid)
TAKE_SNAPSHOT_ACTIONS_MENU = "//*[normalize-space()='Take Snapshot']"
IBM_STORAGE_ACTIONS_MENU = "//clr-dropdown//button[contains(.,'IBM Storage')]"

# ── Storage Systems list (plugin iframe) ──────────────────────────────────────
ADD_STORAGE_SYSTEM_BTN = "//button[normalize-space()='ADD STORAGE SYSTEM']"
CREATE_DATASTORE_BTN = (
    "//button[normalize-space()='CREATE DATASTORE' or contains(.,'Create Datastore')]"
)


def storage_system_row(alias: str) -> str:
    """Datagrid row for a registered storage-system alias (live: clr-dg-row)."""
    return f"//clr-dg-row[contains(., '{alias}')]"


def storage_system_nav_link(alias: str) -> str:
    """Left-nav link under Storage Systems (live: a[@title=alias])."""
    return f"//a[@title='{alias}']"


# ── Add Storage System wizard (live multi-step clr-wizard) ────────────────────
# Step 1 Connect: URL / Username / Password → VALIDATE
# Step 2 Storage System Details: alias
# Step 3 NVMe Subsystem Selection (gateway group associated with subsystem row)
# Step 4 Pool Selection (pool type filter includes 'replicated')
# Step 5 Review
ADD_CLUSTER_ALIAS_INPUT = "//input[@name='alias' or @formcontrolname='alias']"
ADD_CLUSTER_MGMT_IP_INPUT = (
    "//input[@name='cephClusterIp' or @formcontrolname='ip']"
)
ADD_CLUSTER_USERNAME_INPUT = (
    "//input[@name='cephClusterUsername' or @formcontrolname='username']"
)
ADD_CLUSTER_PASSWORD_INPUT = (
    "//input[@type='password' and (@name='password' or @formcontrolname='password')]"
)
# No free-text gateway field on Connect step; remaining guess for later wizard step
# (subsystem / gateway selection). Prefer gateway_group_row() when selecting a grid row.
ADD_CLUSTER_GATEWAY_GROUP_INPUT = (
    "//input[contains(@formcontrolname,'gateway') or contains(@name,'gateway') "
    "or contains(@aria-label,'Gateway') or contains(@placeholder,'Gateway')]"
)
# Live step-1 primary action is VALIDATE (not Save). Broader match covers later steps.
ADD_CLUSTER_SAVE_BTN = (
    "//button[normalize-space()='VALIDATE' or normalize-space()='FINISH' "
    "or normalize-space()='ADD']"
)
ADD_CLUSTER_VALIDATE_BTN = "//button[normalize-space()='VALIDATE']"
ADD_CLUSTER_NEXT_BTN = "//button[normalize-space()='NEXT' or normalize-space()='Next']"
ADD_CLUSTER_FINISH_BTN = (
    "//button[normalize-space()='FINISH' or normalize-space()='Finish' "
    "or normalize-space()='ADD']"
)
ADD_CLUSTER_CANCEL_BTN = (
    "//button[normalize-space()='CANCEL' or contains(.,'Cancel')]"
)


def gateway_group_row(gateway_group: str) -> str:
    """Select a gateway/subsystem datagrid row by visible gateway group name."""
    return f"//clr-dg-row[contains(., '{gateway_group}')]"


# ── Create Datastore wizard ───────────────────────────────────────────────────
# Button not reachable live: registered systems are in error / detail fails to load.
# Entry point expected on storage-system detail; fields remain Task-5 guesses.
CREATE_DATASTORE_NAME_INPUT = (
    "//input[@name='name' or @formcontrolname='name' "
    "or contains(@formcontrolname,'datastore')]"
)
CREATE_DATASTORE_SIZE_INPUT = (
    "//input[contains(@name,'size') or contains(@formcontrolname,'size')]"
)
CREATE_DATASTORE_POOL_ROW = "//clr-dg-row[contains(., '{}')]"


def create_datastore_pool_row(pool_name: str) -> str:
    return CREATE_DATASTORE_POOL_ROW.format(pool_name)


# ── Pool Details / discovery labels ───────────────────────────────────────────
# Add-wizard Pool Selection exposes a 'replicated' column filter (live aria-label).
# Erasure label not observed (systems in error); keep common Ceph UI text.
POOL_TYPE_REPLICA = "replicated"
POOL_TYPE_ERASURE = "erasure"
POOL_TYPE_REPLICA_XPATH = (
    "//clr-dg-cell[contains(translate(., 'REPLICATED', 'replicated'), 'replicated') "
    "or contains(., 'Replica')]"
)
POOL_TYPE_ERASURE_XPATH = (
    "//clr-dg-cell[contains(translate(., 'ERASURE', 'erasure'), 'erasure') "
    "or contains(., 'Erasure')]"
)

# ── Location awareness (Add / Edit / Detail / Create Datastore) ───────────────
# Seeded for stretch/location UI; refine against a live location-aware plugin build.
EDIT_STORAGE_SYSTEM_BTN = (
    "//button[normalize-space()='EDIT' or normalize-space()='Edit' "
    "or contains(@aria-label,'Edit')]"
)
ADD_CLUSTER_LOCATION_SELECT = (
    "//select[@name='location' or @formcontrolname='location']"
    " | //clr-select[@formcontrolname='location']//select"
    " | //*[@formcontrolname='location' or @name='location']"
    "[self::select or self::input or contains(@class,'clr-select') "
    "or contains(@class,'dropdown')]"
)
ADD_CLUSTER_LOCATION_CLEAR_BTN = (
    "//button[contains(@aria-label,'Clear') and "
    "(contains(@aria-label,'ocation') or contains(.,'Clear'))]"
    " | //button[normalize-space()='Clear' or normalize-space()='CLEAR']"
    " | //*[@formcontrolname='location']/following::button[contains(.,'Clear')][1]"
)


def location_option(location: str) -> str:
    """Option / dropdown item for a Ceph location name."""
    return (
        f"//option[normalize-space()='{location}']"
        f" | //button[normalize-space()='{location}']"
        f" | //*[@role='option' and normalize-space()='{location}']"
        f" | //clr-dropdown-menu//*[normalize-space()='{location}']"
    )


def cluster_detail_location(location: str | None = None) -> str:
    """Cluster detail view location label or value."""
    if location:
        return (
            "//*[contains(translate(normalize-space(.),'LOCATION','location'),'location')]"
            f"/following::*[contains(normalize-space(.),'{location}')][1]"
            f" | //*[contains(@class,'location') and contains(.,'{location}')]"
            f" | //clr-dg-cell[contains(.,'{location}')]"
        )
    return (
        "//*[contains(translate(normalize-space(.),'LOCATION','location'),'location')]"
        " | //*[contains(@class,'location') or @formcontrolname='location']"
    )


CREATE_DATASTORE_LOCATION_FIELD = (
    "//*[contains(@formcontrolname,'location') or @name='location' "
    "or contains(@aria-label,'Location') or contains(normalize-space(.),'Location')]"
    "[self::input or self::select or self::span or self::div or self::label "
    "or contains(@class,'clr-form') or contains(@class,'readonly')]"
)
CREATE_DATASTORE_LOCATION_READONLY = (
    "//input[(@name='location' or @formcontrolname='location') and (@readonly or @disabled)]"
    " | //*[@formcontrolname='location' and (@aria-readonly='true' or @aria-disabled='true')]"
    " | //*[contains(@class,'location') and (contains(@class,'readonly') "
    "or contains(@class,'disabled'))]"
)
