"""Snapshot then delete a stretched datastore; verify namespaces gone (IBMCEPH-14542)."""

from __future__ import annotations

import logging
import time
from typing import Any

import pytest
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import effective_datacenter, require_str
from src.ceph_cli import assert_namespaces_absent
from src.source import openInDeveloperMode, switchToIframe, switch_to_default_content
from tests import plugin_selectors as S
from tests.plugin_grid import find_snap_row_across_pages
from tests.plugin_nav import goto_datastore_snapshots

log = logging.getLogger(__name__)


def _snapshot_name(case_config: dict[str, Any]) -> str:
    snap = case_config.get("snapshot") or {}
    return require_str(snap, "name")


def _confirm_modal_if_present(driver: WebDriver, wait_s: int = 8) -> None:
    try:
        short = WebDriverWait(driver, wait_s)
        short.until(EC.element_to_be_clickable((By.XPATH, S.PROTECT_CONFIRM)))
        driver.find_element(By.XPATH, S.PROTECT_CONFIRM).click()
    except TimeoutException:
        log.debug("No Confirm modal appeared within %ss", wait_s)


def _take_snapshot(driver: WebDriver, wait: WebDriverWait, snap_name: str) -> None:
    wait.until(EC.element_to_be_clickable((By.XPATH, S.TAKE_SNAPSHOT)))
    driver.find_element(By.XPATH, S.TAKE_SNAPSHOT).click()
    wait.until(EC.presence_of_element_located((By.XPATH, S.SNAPSHOT_NAME_INPUT)))
    name_input = driver.find_element(By.XPATH, S.SNAPSHOT_NAME_INPUT)
    name_input.clear()
    name_input.send_keys(snap_name)
    wait.until(EC.element_to_be_clickable((By.XPATH, S.TAKE_SNAPSHOT_MODAL_CONFIRM)))
    driver.find_element(By.XPATH, S.TAKE_SNAPSHOT_MODAL_CONFIRM).click()
    wait.until(EC.invisibility_of_element_located((By.XPATH, "//app-take-snapshot-modal-body")))


def _delete_snapshot(driver: WebDriver, wait: WebDriverWait, snap_name: str) -> None:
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


def _delete_vmfs_datastore(
    driver: WebDriver,
    wait: WebDriverWait,
    *,
    host: str,
    datacenter: str,
    datastore_name: str,
    ibm_menu_v8: bool,
) -> None:
    switch_to_default_content(driver)
    tree = S.STORAGE_TREE
    wait.until(
        EC.presence_of_element_located(
            (By.XPATH, f"{tree}//*//div[contains(.,'{host}')]/../../button")
        )
    )
    driver.find_element(
        By.XPATH, f"{tree}//*//div[contains(.,'{host}')]/../../button"
    ).click()
    wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, f"{tree}//*//div[contains(.,'{datacenter}')]/../../button")
        )
    )
    driver.find_element(
        By.XPATH, f"{tree}//*//div[contains(.,'{datacenter}')]/../../button"
    ).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@title='{datastore_name}']")))
    driver.find_element(By.XPATH, f"//div[@title='{datastore_name}']").click()
    wait.until(EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Actions']")))
    driver.find_element(By.XPATH, "//button[normalize-space()='Actions']").click()
    ibm_xpath = (
        "//clr-dropdown//button[contains(.,'IBM Storage')]"
        if ibm_menu_v8
        else "//span[@class='vui-menuitem-label-text'][normalize-space()='IBM Storage']"
    )
    wait.until(EC.element_to_be_clickable((By.XPATH, ibm_xpath)))
    driver.find_element(By.XPATH, ibm_xpath).click()
    wait.until(
        EC.presence_of_element_located(
            (By.XPATH, "//span[contains(text(),'Delete VMFS Datastore')]")
        )
    )
    driver.find_element(By.XPATH, "//span[contains(text(),'Delete VMFS Datastore')]").click()
    switchToIframe(driver, True)
    wait.until(EC.element_to_be_clickable((By.XPATH, "//button[normalize-space()='Delete']")))
    driver.find_element(By.XPATH, "//button[normalize-space()='Delete']").click()
    wait.until(EC.invisibility_of_element_located((By.XPATH, "//button[normalize-space()='Delete']")))


@pytest.mark.integration
@pytest.mark.plugin
@pytest.mark.location
@pytest.mark.snapshot
@pytest.mark.datastore
@pytest.mark.regression
@pytest.mark.topology("stretch")
def test_stretched_datastore_lifecycle(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    host = settings.vsphere_host_label
    if not host:
        pytest.fail("Set VSPHERE_HOST_LABEL in .env")
    datastore_name = require_str(case_config, "datastore_name")
    admin_ip = require_str(case_config, "admin_ip")
    snap_name = _snapshot_name(case_config)
    datacenter = effective_datacenter(case_config, settings)
    ibm_menu_v8 = bool(case_config.get("ibm_menu_v8", False))

    openInDeveloperMode(driver)
    wait = goto_datastore_snapshots(driver, host, datacenter, datastore_name)
    _take_snapshot(driver, wait, snap_name)
    find_snap_row_across_pages(driver, snap_name)
    driver.save_screenshot(str(screenshot_dir / "stretched_ds_snapshot_taken.png"))
    _delete_snapshot(driver, wait, snap_name)

    wait_outer = WebDriverWait(driver, 45)
    _delete_vmfs_datastore(
        driver,
        wait_outer,
        host=host,
        datacenter=datacenter,
        datastore_name=datastore_name,
        ibm_menu_v8=ibm_menu_v8,
    )
    time.sleep(int(case_config.get("namespace_wait_s", 20)))
    assert_namespaces_absent(admin_ip, datastore_name)
    driver.save_screenshot(str(screenshot_dir / "stretched_ds_deleted.png"))
    log.info("Stretched datastore lifecycle done: %s", datastore_name)
