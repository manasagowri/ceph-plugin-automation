"""Protect then unprotect a single named snapshot in the plugin iframe."""

from __future__ import annotations

import logging
from typing import Any

import pytest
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


_DEFAULT_PROTECT_TOGGLE_XPATH = (
    "/html/body/app-root/div/app-datastore-snapshots/div[2]/app-protect-snapshot/clr-modal/"
    "div/div[2]/div[2]/div/div[2]/div/form/div/div/div[1]"
)


def _protect_toggle_xpath(case_config: dict[str, Any]) -> str:
    protect = case_config.get("protect") or {}
    override = protect.get("toggle_xpath")
    if override:
        return str(override)
    # Prefer plugin_selectors constant when seeded (Task 3+); else scale-test default.
    return str(getattr(S, "PROTECT_TOGGLE_XPATH", _DEFAULT_PROTECT_TOGGLE_XPATH))


def _set_snapshot_protected(
    driver: WebDriver,
    wait: WebDriverWait,
    snap_name: str,
    toggle_xpath: str,
    *,
    action: str,
) -> None:
    log.info("%s snapshot %s", action.capitalize(), snap_name)
    row = find_snap_row_across_pages(driver, snap_name)
    row.click()

    wait.until(EC.element_to_be_clickable((By.XPATH, S.PROTECT_ICON)))
    driver.find_element(By.XPATH, S.PROTECT_ICON).click()
    wait.until(EC.presence_of_element_located((By.XPATH, S.EDIT_SNAPSHOT_STATE_H3)))
    wait.until(EC.element_to_be_clickable((By.XPATH, toggle_xpath)))
    driver.find_element(By.XPATH, toggle_xpath).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, S.PROTECT_CONFIRM)))
    driver.find_element(By.XPATH, S.PROTECT_CONFIRM).click()
    wait.until(EC.invisibility_of_element_located((By.XPATH, S.EDIT_SNAPSHOT_STATE_H3)))
    log.info("Snapshot %s: %s", action, snap_name)


@pytest.mark.integration
@pytest.mark.plugin
@pytest.mark.snapshot
@pytest.mark.regression
@pytest.mark.topology("standalone")
def test_protect_snapshot(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    host = settings.vsphere_host_label
    if not host:
        pytest.fail("Set VSPHERE_HOST_LABEL in .env")

    datastore_name = require_str(case_config, "datastore_name")
    datacenter = effective_datacenter(case_config, settings)
    snap_name = _snapshot_name(case_config)
    toggle_xpath = _protect_toggle_xpath(case_config)

    wait = goto_datastore_snapshots(driver, host, datacenter, datastore_name)
    driver.save_screenshot(str(screenshot_dir / "protect_snapshot_grid.png"))

    _set_snapshot_protected(driver, wait, snap_name, toggle_xpath, action="protect")
    _set_snapshot_protected(driver, wait, snap_name, toggle_xpath, action="unprotect")

    driver.save_screenshot(str(screenshot_dir / "protect_snapshot_done.png"))