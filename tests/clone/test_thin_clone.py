"""Thin-clone one named snapshot onto a target pool cell in the plugin iframe."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import clone_target_pool_cell, effective_datacenter, require_str
from tests import plugin_selectors as S
from tests.plugin_grid import find_snap_row_across_pages
from tests.plugin_nav import goto_datastore_snapshots

log = logging.getLogger(__name__)

CLONE_DS_NAME_INPUT = "//input[@type='text' and @name='datastoreName']"
WIZARD_NEXT_BTN = "//button[contains(text(),'Next')]"
WIZARD_COPY_BTN = "//button[contains(text(),'Copy')]"


def _snapshot_name(case_config: dict[str, Any]) -> str:
    snap = case_config.get("snapshot") or {}
    return require_str(snap, "name")


def _clone_name(case_config: dict[str, Any]) -> str:
    clone = case_config.get("clone") or {}
    return require_str(clone, "name")


def _pool_cell_xpath(pool_cell: str) -> str:
    return (
        f"//clr-dg-cell[contains(text(),'{pool_cell}')]/ancestor::div[2]/preceding-sibling::div[1]/div[@role='gridcell']"
    )


def _wait_for_clone_completion(driver: WebDriver, snapshot_name: str) -> None:
    wait = WebDriverWait(driver, 120)
    wait.until(EC.invisibility_of_element_located((By.XPATH, "//span[@class='spinner']")))
    wait.until(
        EC.element_to_be_clickable((By.XPATH, f"//clr-dg-cell[normalize-space()='{snapshot_name}']"))
    )
    log.info("Clone completed for snapshot %s", snapshot_name)


def _thin_clone_snapshot(
    driver: WebDriver,
    wait: WebDriverWait,
    snap_name: str,
    clone_name: str,
    pool_cell: str,
) -> None:
    log.info("Thin clone %s -> %s (pool cell %s)", snap_name, clone_name, pool_cell)
    row = find_snap_row_across_pages(driver, snap_name)
    row.click()

    wait.until(EC.element_to_be_clickable((By.XPATH, S.CLONE_ICON)))
    driver.find_element(By.XPATH, S.CLONE_ICON).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, S.THIN_CLONE_LABEL)))
    driver.find_element(By.XPATH, S.THIN_CLONE_LABEL).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, WIZARD_NEXT_BTN)))
    driver.find_element(By.XPATH, WIZARD_NEXT_BTN).click()

    wait.until(EC.presence_of_element_located((By.XPATH, CLONE_DS_NAME_INPUT)))
    name_input = driver.find_element(By.XPATH, CLONE_DS_NAME_INPUT)
    name_input.clear()
    name_input.send_keys(clone_name)
    wait.until(EC.element_to_be_clickable((By.XPATH, WIZARD_NEXT_BTN)))
    driver.find_element(By.XPATH, WIZARD_NEXT_BTN).click()

    pool_xpath = _pool_cell_xpath(pool_cell)
    wait.until(EC.element_to_be_clickable((By.XPATH, pool_xpath)))
    driver.find_element(By.XPATH, pool_xpath).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, WIZARD_NEXT_BTN)))
    driver.find_element(By.XPATH, WIZARD_NEXT_BTN).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, WIZARD_COPY_BTN)))
    driver.find_element(By.XPATH, WIZARD_COPY_BTN).click()
    _wait_for_clone_completion(driver, snap_name)


@pytest.mark.integration
@pytest.mark.plugin
@pytest.mark.clone
@pytest.mark.regression
@pytest.mark.topology("standalone")
def test_thin_clone(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    host = settings.vsphere_host_label
    if not host:
        pytest.fail("Set VSPHERE_HOST_LABEL in .env")

    datastore_name = require_str(case_config, "datastore_name")
    datacenter = effective_datacenter(case_config, settings)
    snap_name = _snapshot_name(case_config)
    clone_name = _clone_name(case_config)
    pool_cell = clone_target_pool_cell(case_config)

    wait = goto_datastore_snapshots(driver, host, datacenter, datastore_name)
    driver.save_screenshot(str(screenshot_dir / "thin_clone_grid.png"))

    _thin_clone_snapshot(driver, wait, snap_name, clone_name, pool_cell)

    driver.save_screenshot(str(screenshot_dir / "thin_clone_done.png"))