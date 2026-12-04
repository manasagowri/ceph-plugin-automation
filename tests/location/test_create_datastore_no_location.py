"""Create an ordinary datastore when the cluster has no location (IBMCEPH-14542 / TC2)."""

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
def test_create_datastore_no_location(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    alias = require_str(case_config, "storage_system_alias")
    pool_name = require_str(case_config, "pool_name")
    datastore_name = require_str(case_config, "datastore_name")
    size_gb = require_str(case_config, "size_gb")
    admin_ip = require_str(case_config, "admin_ip")

    wait = WebDriverWait(driver, 45)
    openInDeveloperMode(driver)
    H.open_plugin_storage_systems(driver, wait)

    H.click_when_ready(driver, wait, S.storage_system_nav_link(alias))
    H.click_when_ready(driver, wait, S.CREATE_DATASTORE_BTN)

    wait.until(
        EC.element_to_be_clickable((By.XPATH, S.create_datastore_pool_row(pool_name)))
    )
    # No location field when the cluster has no location.
    loc_fields = driver.find_elements(By.XPATH, S.CREATE_DATASTORE_LOCATION_FIELD)
    readonly = driver.find_elements(By.XPATH, S.CREATE_DATASTORE_LOCATION_READONLY)
    visible_location = []
    for el in loc_fields + readonly:
        try:
            if el.is_displayed():
                text = (el.text or el.get_attribute("value") or "").strip()
                if text and text.lower() not in ("location",):
                    visible_location.append(text)
                elif el.tag_name.lower() in ("input", "select"):
                    visible_location.append(el.get_attribute("value") or "(empty control)")
        except Exception:
            continue
    if visible_location:
        raise AssertionError(
            f"Create Datastore should omit location when unset; found {visible_location!r}"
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

    time.sleep(int(case_config.get("namespace_wait_s", 15)))
    assert_namespace_locations(admin_ip, datastore_name, None)

    driver.save_screenshot(str(screenshot_dir / "create_datastore_no_location_done.png"))
    log.info("Datastore created with no location tag: %s", datastore_name)
