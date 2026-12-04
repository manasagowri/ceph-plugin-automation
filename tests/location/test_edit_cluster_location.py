"""Change or clear location on an existing storage system (IBMCEPH-14542)."""

from __future__ import annotations

import logging

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import require_str
from src.ceph_cli import assert_gateway_location
from src.source import openInDeveloperMode
from tests import plugin_selectors as S
from tests.location import helpers as H

log = logging.getLogger(__name__)


@pytest.mark.integration
@pytest.mark.plugin
@pytest.mark.location
@pytest.mark.storage_system
@pytest.mark.regression
@pytest.mark.topology("stretch")
def test_edit_cluster_location(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    alias = require_str(case_config, "alias")
    from_location = require_str(case_config, "from_location")
    to_location = require_str(case_config, "to_location")
    admin_ip = require_str(case_config, "admin_ip")
    clear_after = bool(case_config.get("clear_after", True))

    wait = WebDriverWait(driver, 45)
    openInDeveloperMode(driver)
    H.open_plugin_storage_systems(driver, wait)

    rows = driver.find_elements(By.XPATH, S.storage_system_row(alias))
    if not rows:
        pytest.fail(f"Storage system alias not registered (edit requires it): {alias}")

    H.click_when_ready(driver, wait, S.storage_system_nav_link(alias))
    H.assert_detail_location(driver, wait, from_location)

    H.click_when_ready(driver, wait, S.EDIT_STORAGE_SYSTEM_BTN)
    wait.until(EC.presence_of_element_located((By.XPATH, S.ADD_CLUSTER_LOCATION_SELECT)))
    # Edit dialog should open with current location filled in.
    body = driver.find_element(By.XPATH, "//body").text
    if from_location not in body:
        log.warning("Current location %s not visible in edit dialog text", from_location)

    H.select_location(driver, wait, to_location)
    # Save: FINISH / SAVE / UPDATE depending on wizard chrome.
    save_btns = driver.find_elements(
        By.XPATH,
        S.ADD_CLUSTER_FINISH_BTN
        + " | //button[normalize-space()='SAVE' or normalize-space()='Save' "
        "or normalize-space()='UPDATE' or normalize-space()='Update']",
    )
    if not save_btns:
        raise AssertionError("No save button on Edit Cluster dialog")
    wait.until(EC.element_to_be_clickable(save_btns[0]))
    save_btns[0].click()

    wait.until(EC.presence_of_element_located((By.XPATH, S.storage_system_nav_link(alias))))
    H.click_when_ready(driver, wait, S.storage_system_nav_link(alias))
    H.assert_detail_location(driver, wait, to_location)
    assert_gateway_location(admin_ip, to_location)
    driver.save_screenshot(str(screenshot_dir / "edit_cluster_location_changed.png"))

    if not clear_after:
        log.info("Location changed %s → %s for %s (clear skipped)", from_location, to_location, alias)
        return

    H.click_when_ready(driver, wait, S.EDIT_STORAGE_SYSTEM_BTN)
    wait.until(EC.presence_of_element_located((By.XPATH, S.ADD_CLUSTER_LOCATION_SELECT)))
    H.clear_location(driver, wait)
    save_btns = driver.find_elements(
        By.XPATH,
        S.ADD_CLUSTER_FINISH_BTN
        + " | //button[normalize-space()='SAVE' or normalize-space()='Save' "
        "or normalize-space()='UPDATE' or normalize-space()='Update']",
    )
    wait.until(EC.element_to_be_clickable(save_btns[0]))
    save_btns[0].click()

    H.click_when_ready(driver, wait, S.storage_system_nav_link(alias))
    H.assert_detail_location(driver, wait, None)
    assert_gateway_location(admin_ip, None)
    driver.save_screenshot(str(screenshot_dir / "edit_cluster_location_cleared.png"))
    log.info("Location cleared for %s after change to %s", alias, to_location)
