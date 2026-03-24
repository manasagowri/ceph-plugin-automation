"""Create many datastore snapshots (scale) inside the plugin iframe."""

from __future__ import annotations

import logging

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import effective_datacenter, require_str, snapshot_index_range
from src.source import openInDeveloperMode, switchToIframe

log = logging.getLogger(__name__)

TREE = "//vsc-inventory-tree-view[@tree-id='vsphere.core.storageInventorySpec']"


@pytest.mark.headless
@pytest.mark.integration
def test_snapshot_scale(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    host = settings.vsphere_host_label
    if not host:
        pytest.fail("Set VSPHERE_HOST_LABEL in .env")

    datastore_name = require_str(case_config, "datastore_name")
    datacenter = effective_datacenter(case_config, settings)
    start, end, snap_prefix = snapshot_index_range(case_config)

    wait = WebDriverWait(driver, 45)
    wait.until(
        EC.any_of(
            EC.presence_of_element_located((By.XPATH, "//button[@aria-label='Storage']")),
            EC.presence_of_element_located((By.XPATH, "//*[@id='clr-tab-link-16']")),
        )
    )
    driver.save_screenshot(str(screenshot_dir / "login_success.png"))

    wait.until(EC.element_to_be_clickable((By.XPATH, "//*[@id='clr-tab-link-16']")))
    driver.find_element(By.XPATH, "//*[@id='clr-tab-link-16']").click()

    openInDeveloperMode(driver)
    log.info("Selecting datastore %s", datastore_name)
    wait.until(EC.element_to_be_clickable((By.XPATH, f"{TREE}//*//div[contains(.,'{host}')]/../../button")))
    driver.find_element(By.XPATH, f"{TREE}//*//div[contains(.,'{host}')]/../../button").click()
    wait.until(EC.element_to_be_clickable((By.XPATH, f"{TREE}//*//div[contains(.,'{datacenter}')]/../../button")))
    driver.find_element(By.XPATH, f"{TREE}//*//div[contains(.,'{datacenter}')]/../../button").click()

    openInDeveloperMode(driver)
    wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@title='{datastore_name}']")))
    driver.find_element(By.XPATH, f"//div[@title='{datastore_name}']").click()

    wait.until(EC.element_to_be_clickable((By.XPATH, "//button[text()='Configure']")))
    driver.find_element(By.XPATH, "//button[text()='Configure']").click()
    wait.until(EC.element_to_be_clickable((By.XPATH, "//button[span[contains(text(),'Datastore Snapshots')]]")))
    driver.find_element(By.XPATH, "//button[span[contains(text(),'Datastore Snapshots')]]").click()

    switchToIframe(driver, True)
    wait = WebDriverWait(driver, 25)

    for i in range(start, end):
        snapshot_name = f"{snap_prefix}{i}"
        log.info("Taking snapshot %s", snapshot_name)
        wait.until(
            EC.element_to_be_clickable((By.XPATH, "//app-datastore-snapshots//button[contains(text(),'Take Snapshot')]"))
        )
        driver.find_element(By.XPATH, "//app-datastore-snapshots//button[contains(text(),'Take Snapshot')]").click()

        wait.until(EC.presence_of_element_located((By.XPATH, "//input[@name='name']")))
        driver.find_element(By.XPATH, "//input[@name='name']").clear()
        driver.find_element(By.XPATH, "//input[@name='name']").send_keys(snapshot_name)

        wait.until(
            EC.element_to_be_clickable(
                (By.XPATH, "//app-take-snapshot-modal-body//button[contains(text(),'Take Snapshot')]")
            )
        )
        driver.find_element(
            By.XPATH, "//app-take-snapshot-modal-body//button[contains(text(),'Take Snapshot')]"
        ).click()
        wait.until(EC.invisibility_of_element_located((By.XPATH, "//app-take-snapshot-modal-body")))
        log.info("Snapshot taken: %s", snapshot_name)
