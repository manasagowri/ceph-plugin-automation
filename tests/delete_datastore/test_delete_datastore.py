"""Delete a VMFS datastore via IBM Storage menu (Actions flow)."""

from __future__ import annotations

import logging

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import effective_datacenter, require_str
from src.source import openInDeveloperMode, switchToIframe

log = logging.getLogger(__name__)

TREE = "//vsc-inventory-tree-view[@tree-id='vsphere.core.storageInventorySpec']"


@pytest.mark.integration
def test_delete_vmfs_datastore(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    datastore_name = require_str(case_config, "datastore_name")
    datacenter = effective_datacenter(case_config, settings)
    host = settings.vsphere_host_label
    if not host:
        pytest.fail("Set VSPHERE_HOST_LABEL (or a VSPHERE_URL with a host) in .env")

    v8 = bool(case_config.get("ibm_menu_v8", False))
    ibm_xpath = (
        "//clr-dropdown//button[contains(.,'IBM Storage')]"
        if v8
        else "//span[@class='vui-menuitem-label-text'][normalize-space()='IBM Storage']"
    )

    wait = WebDriverWait(driver, 25)
    wait.until(EC.presence_of_element_located((By.XPATH, "//*[@id='clr-tab-link-16']")))
    log.info("Post-login UI ready")

    log.info("Deleting datastore %s", datastore_name)
    wait.until(EC.presence_of_element_located((By.XPATH, f"{TREE}//*//div[contains(.,'{host}')]/../../button")))
    driver.find_element(By.XPATH, f"{TREE}//*//div[contains(.,'{host}')]/../../button").click()
    wait.until(EC.element_to_be_clickable((By.XPATH, f"{TREE}//*//div[contains(.,'{datacenter}')]/../../button")))
    driver.find_element(By.XPATH, f"{TREE}//*//div[contains(.,'{datacenter}')]/../../button").click()

    openInDeveloperMode(driver)
    wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@title='{datastore_name}']")))
    driver.find_element(By.XPATH, f"//div[@title='{datastore_name}']").click()
    wait.until(EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Actions']")))
    driver.find_element(By.XPATH, "//button[normalize-space()='Actions']").click()
    wait.until(EC.element_to_be_clickable((By.XPATH, ibm_xpath)))
    driver.find_element(By.XPATH, ibm_xpath).click()
    wait.until(EC.presence_of_element_located((By.XPATH, "//span[contains(text(),'Delete VMFS Datastore')]")))
    driver.find_element(By.XPATH, "//span[contains(text(),'Delete VMFS Datastore')]").click()

    switchToIframe(driver, True)
    wait.until(EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Delete']")))
    driver.find_element(By.XPATH, "//button[normalize-space()='Delete']").click()
    wait.until(EC.invisibility_of_element_located((By.XPATH, "//button[normalize-space()='Delete']")))
    log.info("Datastore delete submitted: %s", datastore_name)
    driver.save_screenshot(str(screenshot_dir / "delete_datastore_done.png"))
