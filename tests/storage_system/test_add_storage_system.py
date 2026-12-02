"""Add a storage system from the IBM Storage plugin UI."""

from __future__ import annotations

import logging
import os

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import require_str
from src.source import (
    PluginIframeContext,
    openInDeveloperMode,
    switch_to_default_content,
    switch_to_plugin_iframe,
)
from tests import plugin_selectors as S

log = logging.getLogger(__name__)


def _dismiss_notifications(driver) -> None:
    for el in driver.find_elements(
        By.XPATH, "//button[contains(@aria-label,'Close the notification')]"
    ):
        try:
            el.click()
        except Exception:
            pass


def _open_plugin_storage_systems(driver, wait: WebDriverWait) -> None:
    """Menu → IBM Storage Ceph → generic plugin iframe (Storage Systems list)."""
    switch_to_default_content(driver)
    _dismiss_notifications(driver)
    wait.until(EC.element_to_be_clickable((By.XPATH, S.PRODUCT_MENU_BTN)))
    driver.find_element(By.XPATH, S.PRODUCT_MENU_BTN).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, S.IBM_STORAGE_CEPH_MENU)))
    driver.find_element(By.XPATH, S.IBM_STORAGE_CEPH_MENU).click()
    switch_to_plugin_iframe(driver, PluginIframeContext.GENERIC, timeout_s=45)
    wait.until(EC.element_to_be_clickable((By.XPATH, S.ADD_STORAGE_SYSTEM_BTN)))


def _fill(driver, xpath: str, value: str) -> None:
    el = driver.find_element(By.XPATH, xpath)
    el.clear()
    el.send_keys(value)


def _click_when_ready(driver, wait: WebDriverWait, xpath: str) -> None:
    wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
    driver.find_element(By.XPATH, xpath).click()


def _click_next_or_finish(driver, wait: WebDriverWait) -> None:
    """Advance wizard: prefer NEXT, else FINISH/ADD (review step)."""
    wait.until(
        EC.any_of(
            EC.element_to_be_clickable((By.XPATH, S.ADD_CLUSTER_NEXT_BTN)),
            EC.element_to_be_clickable((By.XPATH, S.ADD_CLUSTER_FINISH_BTN)),
        )
    )
    next_btns = driver.find_elements(By.XPATH, S.ADD_CLUSTER_NEXT_BTN)
    if next_btns and next_btns[0].is_enabled():
        next_btns[0].click()
        return
    _click_when_ready(driver, wait, S.ADD_CLUSTER_FINISH_BTN)


@pytest.mark.integration
@pytest.mark.plugin
@pytest.mark.storage_system
@pytest.mark.regression
@pytest.mark.topology("standalone")
def test_add_storage_system(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    alias = require_str(case_config, "alias")
    management_ip = require_str(case_config, "management_ip")
    gateway_group = require_str(case_config, "gateway_group")
    username = (
        (os.environ.get("PLUGIN_CLUSTER_USERNAME") or "").strip()
        or settings.plugin_cluster_username
    )
    password = (
        (os.environ.get("PLUGIN_CLUSTER_PASSWORD") or "").strip()
        or settings.plugin_cluster_password
    )
    if not username or not password:
        pytest.fail("Set PLUGIN_CLUSTER_USERNAME and PLUGIN_CLUSTER_PASSWORD in .env")

    wait = WebDriverWait(driver, 45)

    openInDeveloperMode(driver)
    _open_plugin_storage_systems(driver, wait)

    # Skip mutating lab if this alias is already registered.
    existing = driver.find_elements(By.XPATH, S.storage_system_row(alias))
    if existing:
        pytest.skip(f"Storage system alias already present: {alias}")

    _click_when_ready(driver, wait, S.ADD_STORAGE_SYSTEM_BTN)
    # Wizard opens in the same generic plugin iframe (not a separate modal host).

    # Step 1 — Connect: URL / Username / Password → VALIDATE
    wait.until(EC.presence_of_element_located((By.XPATH, S.ADD_CLUSTER_MGMT_IP_INPUT)))
    _fill(driver, S.ADD_CLUSTER_MGMT_IP_INPUT, management_ip)
    _fill(driver, S.ADD_CLUSTER_USERNAME_INPUT, username)
    _fill(driver, S.ADD_CLUSTER_PASSWORD_INPUT, password)
    _click_when_ready(driver, wait, S.ADD_CLUSTER_VALIDATE_BTN)

    # Step 2 — Storage System Details: alias → NEXT
    wait.until(EC.element_to_be_clickable((By.XPATH, S.ADD_CLUSTER_ALIAS_INPUT)))
    _fill(driver, S.ADD_CLUSTER_ALIAS_INPUT, alias)
    _click_next_or_finish(driver, wait)

    # Step 3 — NVMe Subsystem Selection: select gateway group row → NEXT
    wait.until(EC.element_to_be_clickable((By.XPATH, S.gateway_group_row(gateway_group))))
    driver.find_element(By.XPATH, S.gateway_group_row(gateway_group)).click()
    _click_next_or_finish(driver, wait)

    # Step 4 — Pool Selection: pick first available pool row if any → NEXT
    wait.until(
        EC.any_of(
            EC.presence_of_element_located((By.XPATH, "//clr-dg-row")),
            EC.element_to_be_clickable((By.XPATH, S.ADD_CLUSTER_NEXT_BTN)),
            EC.element_to_be_clickable((By.XPATH, S.ADD_CLUSTER_FINISH_BTN)),
        )
    )
    pool_rows = driver.find_elements(By.XPATH, "//clr-dg-row")
    if pool_rows:
        pool_rows[0].click()
    _click_next_or_finish(driver, wait)

    # Step 5 — Review → FINISH
    _click_when_ready(driver, wait, S.ADD_CLUSTER_FINISH_BTN)

    wait.until(EC.presence_of_element_located((By.XPATH, S.storage_system_row(alias))))
    driver.save_screenshot(str(screenshot_dir / "add_storage_system_done.png"))
    log.info("Storage system added: %s", alias)
