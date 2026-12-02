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