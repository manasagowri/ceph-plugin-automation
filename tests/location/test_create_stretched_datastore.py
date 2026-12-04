"""Create a datastore that inherits the cluster location (IBMCEPH-14542 / TC1)."""

from __future__ import annotations

import logging
import time

import pytest
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.case_fields import require_str
from src.ceph_cli import assert_namespace_locations
from src.source import openInDeveloperMode
from tests import plugin_selectors as S
from tests.location import helpers as H

log = logging.getLogger(__name__)


@pytest.mark.integration
@pytest.mark.plugin
@pytest.mark.location
@pytest.mark.datastore
@pytest.mark.regression
@pytest.mark.topology("stretch")
def test_create_stretched_datastore(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    alias = require_str(case_config, "storage_system_alias")
    pool_name = require_str(case_config, "pool_name")
    datastore_name = require_str(case_config, "datastore_name")
    size_gb = require_str(case_config, "size_gb")
    expected_location = require_str(case_config, "expected_location")
    admin_ip = require_str(case_config, "admin_ip")

    wait = WebDriverWait(driver, 45)
    openInDeveloperMode(driver)
    H.open_plugin_storage_systems(driver, wait)

    H.click_when_ready(driver, wait, S.storage_system_nav_link(alias))
    H.click_when_ready(driver, wait, S.CREATE_DATASTORE_BTN)

    # Location is pre-populated and not editable.
    wait.until(
        EC.any_of(
            EC.presence_of_element_located((By.XPATH, S.CREATE_DATASTORE_LOCATION_FIELD)),
            EC.presence_of_element_located((By.XPATH, S.CREATE_DATASTORE_LOCATION_READONLY)),
            EC.presence_of_element_located(
                (By.XPATH, S.create_datastore_pool_row(pool_name))
            ),
        )
    )
    loc_fields = driver.find_elements(By.XPATH, S.CREATE_DATASTORE_LOCATION_FIELD)
    readonly = driver.find_elements(By.XPATH, S.CREATE_DATASTORE_LOCATION_READONLY)
    if not loc_fields and not readonly:
        raise AssertionError(
            "Expected a location field on Create Datastore for a located cluster"
        )
    page = driver.find_element(By.XPATH, "//body").text
    if expected_location not in page:
        raise AssertionError(
            f"Create Datastore UI does not show pre-populated location {expected_location!r}"
        )
    for el in loc_fields + readonly:
        enabled = el.is_enabled()
        readonly_attr = (el.get_attribute("readonly") or "").lower()
        disabled_attr = (el.get_attribute("disabled") or "").lower()
        aria_ro = (el.get_attribute("aria-readonly") or "").lower()
        aria_dis = (el.get_attribute("aria-disabled") or "").lower()
        tag = (el.tag_name or "").lower()
        if tag in ("input", "select") and enabled and not (
            readonly_attr or disabled_attr or aria_ro in ("true", "1") or aria_dis in ("true", "1")
        ):
            raise AssertionError("Location field on Create Datastore is editable")

    wait.until(
        EC.element_to_be_clickable((By.XPATH, S.create_datastore_pool_row(pool_name)))
    )
    driver.find_element(By.XPATH, S.create_datastore_pool_row(pool_name)).click()
    name_inputs = driver.find_elements(By.XPATH, S.CREATE_DATASTORE_NAME_INPUT)
    if not name_inputs:
        H.click_next_or_finish(driver, wait)
    wait.until(EC.presence_of_element_located((By.XPATH, S.CREATE_DATASTORE_NAME_INPUT)))
    H.fill(driver, S.CREATE_DATASTORE_NAME_INPUT, datastore_name)
    wait.until(EC.presence_of_element_located((By.XPATH, S.CREATE_DATASTORE_SIZE_INPUT)))
    H.fill(driver, S.CREATE_DATASTORE_SIZE_INPUT, size_gb)
    H.click_when_ready(driver, wait, S.ADD_CLUSTER_FINISH_BTN)

    # Allow NVMe-oF namespaces to appear before Ceph assert.
    time.sleep(int(case_config.get("namespace_wait_s", 15)))
    assert_namespace_locations(admin_ip, datastore_name, expected_location)

    driver.save_screenshot(str(screenshot_dir / "create_stretched_datastore_done.png"))
    log.info(
        "Stretched datastore created: %s location=%s",
        datastore_name,
        expected_location,
    )
