"""Protect snapshots in bulk (paginated grid)."""

from __future__ import annotations

import logging

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import effective_datacenter, require_str, snapshot_index_range
from src.source import openInDeveloperMode, switchToIframe
from tests.plugin_grid import find_snap_row_across_pages

log = logging.getLogger(__name__)

TREE = "//vsc-inventory-tree-view[@tree-id='vsphere.core.storageInventorySpec']"

_DEFAULT_PROTECT_TOGGLE_XPATH = (
    "/html/body/app-root/div/app-datastore-snapshots/div[2]/app-protect-snapshot/clr-modal/"
    "div/div[2]/div[2]/div/div[2]/div/form/div/div/div[1]"
)


@pytest.mark.headless
@pytest.mark.integration
def test_snap_protect_scale(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    host = settings.vsphere_host_label
    if not host:
        pytest.fail("Set VSPHERE_HOST_LABEL in .env")

    datastore_name = require_str(case_config, "datastore_name")
    datacenter = effective_datacenter(case_config, settings)
    start, end, snap_prefix = snapshot_index_range(case_config)

    protect = case_config.get("protect") or {}
    toggle_xpath = str(protect.get("toggle_xpath") or _DEFAULT_PROTECT_TOGGLE_XPATH)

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
        log.info("Protect snapshot %s", snapshot_name)
        row = find_snap_row_across_pages(driver, snapshot_name)
        row.click()

        wait.until(EC.element_to_be_clickable((By.XPATH, "//clr-icon[@shape='lock']/..")))
        driver.find_element(By.XPATH, "//clr-icon[@shape='lock']/..").click()
        wait.until(EC.presence_of_element_located((By.XPATH, "//h3[contains(text(),'Edit snapshot state')]")))
        wait.until(EC.element_to_be_clickable((By.XPATH, toggle_xpath)))
        driver.find_element(By.XPATH, toggle_xpath).click()
        wait.until(
            EC.element_to_be_clickable((By.XPATH, "//button[contains(@class,'btn-danger') and contains(text(),'Confirm')]"))
        )
        driver.find_element(By.XPATH, "//button[contains(@class,'btn-danger') and contains(text(),'Confirm')]").click()
        wait.until(EC.invisibility_of_element_located((By.XPATH, "//h3[contains(text(),'Edit snapshot state')]")))
        log.info("Snapshot protected: %s", snapshot_name)
