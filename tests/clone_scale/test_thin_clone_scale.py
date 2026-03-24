"""Thin-clone snapshots from the Datastore Snapshots grid (paginated)."""

from __future__ import annotations

import logging

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import (
    clone_index_range,
    clone_target_pool_cell,
    effective_datacenter,
    require_str,
)
from src.source import openInDeveloperMode, switchToIframe
from tests.plugin_grid import find_snap_row_across_pages

log = logging.getLogger(__name__)

TREE = "//vsc-inventory-tree-view[@tree-id='vsphere.core.storageInventorySpec']"


def _wait_for_clone_completion(driver, snapshot_name: str) -> None:
    wait = WebDriverWait(driver, 120)
    wait.until(EC.invisibility_of_element_located((By.XPATH, "//span[@class='spinner']")))
    wait.until(EC.element_to_be_clickable((By.XPATH, f"//clr-dg-cell[normalize-space()='{snapshot_name}']")))
    log.info("Clone completed for snapshot %s", snapshot_name)


@pytest.mark.integration
def test_thin_clone_scale(vsphere_driver, settings, case_config):
    driver = vsphere_driver
    host = settings.vsphere_host_label
    if not host:
        pytest.fail("Set VSPHERE_HOST_LABEL in .env")

    datastore_name = require_str(case_config, "datastore_name")
    datacenter = effective_datacenter(case_config, settings)
    snap_prefix = str((case_config.get("snapshot") or {}).get("name_prefix", "snap_"))
    c_start, c_end, clone_prefix = clone_index_range(case_config)
    clone_target = clone_target_pool_cell(case_config)

    wait = WebDriverWait(driver, 120)
    wait.until(
        EC.any_of(
            EC.presence_of_element_located((By.XPATH, "//button[@aria-label='Storage']")),
            EC.presence_of_element_located((By.XPATH, "//*[@id='clr-tab-link-16']")),
        )
    )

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
    wait = WebDriverWait(driver, 60)

    pool_cell_xpath = (
        f"//clr-dg-cell[contains(text(),'{clone_target}')]/ancestor::div[2]/preceding-sibling::div[1]/div[@role='gridcell']"
    )

    for i in range(c_start, c_end):
        snapshot_name = f"{snap_prefix}{i}"
        clone_name = f"{clone_prefix}{i}"
        log.info("Thin clone %s -> %s", snapshot_name, clone_name)
        row = find_snap_row_across_pages(driver, snapshot_name)
        row.click()

        wait.until(EC.element_to_be_clickable((By.XPATH, "//clr-icon[@shape='clone']/..")))
        driver.find_element(By.XPATH, "//clr-icon[@shape='clone']/..").click()
        wait.until(EC.element_to_be_clickable((By.XPATH, "//label[contains(text(),'Thin Clone')]")))
        driver.find_element(By.XPATH, "//label[contains(text(),'Thin Clone')]").click()
        wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Next')]")))
        driver.find_element(By.XPATH, "//button[contains(text(),'Next')]").click()

        wait.until(EC.presence_of_element_located((By.XPATH, "//input[@type='text' and @name='datastoreName']")))
        name_input = driver.find_element(By.XPATH, "//input[@type='text' and @name='datastoreName']")
        name_input.clear()
        name_input.send_keys(clone_name)
        wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Next')]")))
        driver.find_element(By.XPATH, "//button[contains(text(),'Next')]").click()

        wait.until(EC.element_to_be_clickable((By.XPATH, pool_cell_xpath)))
        driver.find_element(By.XPATH, pool_cell_xpath).click()
        wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Next')]")))
        driver.find_element(By.XPATH, "//button[contains(text(),'Next')]").click()
        wait.until(EC.element_to_be_clickable((By.XPATH, "//button[contains(text(),'Copy')]")))
        driver.find_element(By.XPATH, "//button[contains(text(),'Copy')]").click()
        _wait_for_clone_completion(driver, snapshot_name)
