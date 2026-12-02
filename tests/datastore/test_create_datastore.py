"""Create a VMFS datastore on a replica pool via the IBM Storage plugin UI."""

from __future__ import annotations

import logging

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


def _open_plugin(driver, wait: WebDriverWait) -> None:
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
@pytest.mark.datastore
@pytest.mark.regression
@pytest.mark.topology("standalone")
def test_create_datastore(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    alias = require_str(case_config, "storage_system_alias")
    pool_name = require_str(case_config, "pool_name")
    datastore_name = require_str(case_config, "datastore_name")
    size_gb = require_str(case_config, "size_gb")

    wait = WebDriverWait(driver, 45)

    openInDeveloperMode(driver)
    _open_plugin(driver, wait)

    # Select storage system (left nav under Storage Systems).
    _click_when_ready(driver, wait, S.storage_system_nav_link(alias))

    # Create Datastore wizard (fields are Task-3 guesses until a healthy system loads).
    _click_when_ready(driver, wait, S.CREATE_DATASTORE_BTN)

    # Choose pool → name / size → confirm (wizard may span multiple Clarity steps).
    wait.until(
        EC.element_to_be_clickable((By.XPATH, S.create_datastore_pool_row(pool_name)))
    )
    driver.find_element(By.XPATH, S.create_datastore_pool_row(pool_name)).click()

    # Advance if name/size live on a later step; no-op path uses FINISH directly.
    name_inputs = driver.find_elements(By.XPATH, S.CREATE_DATASTORE_NAME_INPUT)
    if not name_inputs:
        _click_next_or_finish(driver, wait)

    wait.until(EC.presence_of_element_located((By.XPATH, S.CREATE_DATASTORE_NAME_INPUT)))
    _fill(driver, S.CREATE_DATASTORE_NAME_INPUT, datastore_name)
    wait.until(EC.presence_of_element_located((By.XPATH, S.CREATE_DATASTORE_SIZE_INPUT)))
    _fill(driver, S.CREATE_DATASTORE_SIZE_INPUT, size_gb)

    _click_when_ready(driver, wait, S.ADD_CLUSTER_FINISH_BTN)

    driver.save_screenshot(str(screenshot_dir / "create_datastore_done.png"))
    log.info(
        "Datastore create submitted: %s (pool=%s, alias=%s, size_gb=%s)",
        datastore_name,
        pool_name,
        alias,
        size_gb,
    )
