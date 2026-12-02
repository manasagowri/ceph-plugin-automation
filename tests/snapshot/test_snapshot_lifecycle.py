"""Single-snapshot create → revert → optional delete in the plugin iframe."""

from __future__ import annotations

import logging
from typing import Any

import pytest
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import effective_datacenter, require_str
from tests import plugin_selectors as S
from tests.plugin_grid import find_snap_row_across_pages
from tests.plugin_nav import goto_datastore_snapshots

log = logging.getLogger(__name__)


def _snapshot_name(case_config: dict[str, Any]) -> str:
    snap = case_config.get("snapshot") or {}
    return require_str(snap, "name")


def _delete_after(case_config: dict[str, Any]) -> bool:
    """Mode 1 default True; Mode 2 override sets snapshot.delete_after false."""
    snap = case_config.get("snapshot") or {}
    if "delete_after" not in snap:
        return True
    value = snap["delete_after"]
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "yes", "on")
    return bool(value)


def _confirm_modal_if_present(driver: WebDriver, wait_s: int = 8) -> None:
    """Click Confirm/OK on a Clarity danger modal when one appears."""
    try:
        short = WebDriverWait(driver, wait_s)
        short.until(EC.element_to_be_clickable((By.XPATH, S.PROTECT_CONFIRM)))
        driver.find_element(By.XPATH, S.PROTECT_CONFIRM).click()
    except TimeoutException:
        # Some flows complete without a Confirm button.
        log.debug("No Confirm modal appeared within %ss", wait_s)


def _take_snapshot(driver: WebDriver, wait: WebDriverWait, snap_name: str) -> None:
    log.info("Taking snapshot %s", snap_name)
    wait.until(EC.element_to_be_clickable((By.XPATH, S.TAKE_SNAPSHOT)))
    driver.find_element(By.XPATH, S.TAKE_SNAPSHOT).click()

    wait.until(EC.presence_of_element_located((By.XPATH, S.SNAPSHOT_NAME_INPUT)))
    name_input = driver.find_element(By.XPATH, S.SNAPSHOT_NAME_INPUT)
    name_input.clear()
    name_input.send_keys(snap_name)

    wait.until(EC.element_to_be_clickable((By.XPATH, S.TAKE_SNAPSHOT_MODAL_CONFIRM)))
    driver.find_element(By.XPATH, S.TAKE_SNAPSHOT_MODAL_CONFIRM).click()
    wait.until(EC.invisibility_of_element_located((By.XPATH, "//app-take-snapshot-modal-body")))
    log.info("Snapshot taken: %s", snap_name)


def _revert_snapshot(driver: WebDriver, wait: WebDriverWait, snap_name: str) -> None:
    log.info("Reverting snapshot %s", snap_name)
    row = find_snap_row_across_pages(driver, snap_name)
    row.click()
    wait.until(EC.element_to_be_clickable((By.XPATH, S.REVERT_SNAPSHOT_BTN)))
    driver.find_element(By.XPATH, S.REVERT_SNAPSHOT_BTN).click()
    _confirm_modal_if_present(driver)
    log.info("Snapshot revert submitted: %s", snap_name)


def _delete_snapshot(driver: WebDriver, wait: WebDriverWait, snap_name: str) -> None:
    log.info("Deleting snapshot %s", snap_name)
    row = find_snap_row_across_pages(driver, snap_name)
    row.click()
    wait.until(EC.element_to_be_clickable((By.XPATH, S.DELETE_SNAPSHOT_BTN)))
    driver.find_element(By.XPATH, S.DELETE_SNAPSHOT_BTN).click()
    _confirm_modal_if_present(driver)
    wait.until(
        EC.invisibility_of_element_located(
            (By.XPATH, f"//clr-dg-cell[normalize-space()='{snap_name}']")
        )
    )
    log.info("Snapshot deleted: %s", snap_name)


@pytest.mark.integration
@pytest.mark.plugin
@pytest.mark.snapshot
@pytest.mark.regression
@pytest.mark.topology("standalone")
def test_snapshot_lifecycle(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    host = settings.vsphere_host_label
    if not host:
        pytest.fail("Set VSPHERE_HOST_LABEL in .env")

    datastore_name = require_str(case_config, "datastore_name")
    datacenter = effective_datacenter(case_config, settings)
    snap_name = _snapshot_name(case_config)
    delete_after = _delete_after(case_config)

    wait = goto_datastore_snapshots(driver, host, datacenter, datastore_name)
    driver.save_screenshot(str(screenshot_dir / "snapshots_iframe.png"))

    _take_snapshot(driver, wait, snap_name)
    _revert_snapshot(driver, wait, snap_name)

    if delete_after:
        _delete_snapshot(driver, wait, snap_name)
    else:
        log.info(
            "snapshot.delete_after is false — leaving %s for protect/clone",
            snap_name,
        )

    driver.save_screenshot(str(screenshot_dir / "snapshot_lifecycle_done.png"))
