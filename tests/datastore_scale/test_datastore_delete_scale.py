"""Delete many datastores (ds_0 ..) via summary Actions menu."""

from __future__ import annotations

import logging

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import datastore_scale_names, effective_datacenter
from src.source import openInDeveloperMode, switchToIframe

log = logging.getLogger(__name__)

TREE = "//vsc-inventory-tree-view[@tree-id='vsphere.core.storageInventorySpec']"


@pytest.mark.integration
def test_datastore_delete_scale(vsphere_driver_alt, settings, screenshot_dir, case_config):
    driver = vsphere_driver_alt
    host = settings.vsphere_host_label
    if not host:
        pytest.fail("Set VSPHERE_HOST_LABEL in .env")

    datacenter = effective_datacenter(case_config, settings)
    ds_names = datastore_scale_names(case_config)

    wait = WebDriverWait(driver, 25)
    wait.until(EC.presence_of_element_located((By.XPATH, "//*[@id='clr-tab-link-16']")))
    driver.save_screenshot(str(screenshot_dir / "login_success.png"))

    wait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='clr-tab-link-16']")))
    driver.find_element(By.XPATH, "//*[@id='clr-tab-link-16']").click()
    wait.until(EC.element_to_be_clickable((By.XPATH, f"{TREE}//*//div[contains(.,'{host}')]/../../button")))
    driver.find_element(By.XPATH, f"{TREE}//*//div[contains(.,'{host}')]/../../button").click()
    wait.until(EC.element_to_be_clickable((By.XPATH, f"{TREE}//*//div[contains(.,'{datacenter}')]/../../button")))
    driver.find_element(By.XPATH, f"{TREE}//*//div[contains(.,'{datacenter}')]/../../button").click()

    ibm_menu_xpath = (
        "//*[@id='main-app-div']/menu-outlet/vmfs-datastore-menu/action-menu/appfx-menu/"
        "clr-dropdown/clr-dropdown-menu/div/focusable-item-collector/clr-dropdown[4]/button"
    )

    for ds_name in ds_names:
        openInDeveloperMode(driver)
        log.info("Deleting datastore %s", ds_name)
        wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@title='{ds_name}']")))
        driver.find_element(By.XPATH, f"//div[@title='{ds_name}']").click()

        wait.until(EC.element_to_be_clickable((By.XPATH, "//button[@data-test-id='summaryActionLink']")))
        driver.find_element(By.XPATH, "//button[@data-test-id='summaryActionLink']").click()
        wait.until(EC.element_to_be_clickable((By.XPATH, ibm_menu_xpath)))
        driver.find_element(By.XPATH, ibm_menu_xpath).click()
        wait.until(EC.element_to_be_clickable((By.XPATH, "//button[span[contains(text(), 'Delete VMFS Datastore')]]")))
        driver.find_element(By.XPATH, "//button[span[contains(text(), 'Delete VMFS Datastore')]]").click()

        switchToIframe(driver, True)
        wait.until(EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Delete']")))
        driver.find_element(By.XPATH, "//button[normalize-space()='Delete']").click()
        wait.until(EC.invisibility_of_element_located((By.XPATH, "//button[normalize-space()='Delete']")))
        log.info("Datastore delete submitted: %s", ds_name)
