"""Add a storage system with a required stretch location (IBMCEPH-14542 / TC1)."""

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
def test_add_cluster_location(vsphere_driver, settings, screenshot_dir, case_config):
    driver = vsphere_driver
    alias = require_str(case_config, "alias")
    management_ip = require_str(case_config, "management_ip")
    gateway_group = require_str(case_config, "gateway_group")
    location = require_str(case_config, "location")
    admin_ip = require_str(case_config, "admin_ip")
    username, password = H.plugin_cluster_creds(settings)

    wait = WebDriverWait(driver, 45)
    openInDeveloperMode(driver)
    H.open_plugin_storage_systems(driver, wait)

    existing = driver.find_elements(By.XPATH, S.storage_system_row(alias))
    if existing:
        pytest.skip(f"Storage system alias already present: {alias}")

    H.click_when_ready(driver, wait, S.ADD_STORAGE_SYSTEM_BTN)
    H.fill_add_cluster_connect(
        driver,
        wait,
        management_ip=management_ip,
        username=username,
        password=password,
    )

    wait.until(EC.element_to_be_clickable((By.XPATH, S.ADD_CLUSTER_ALIAS_INPUT)))
    H.fill(driver, S.ADD_CLUSTER_ALIAS_INPUT, alias)

    # Location dropdown must list Ceph locations; select the configured site.
    wait.until(EC.presence_of_element_located((By.XPATH, S.ADD_CLUSTER_LOCATION_SELECT)))
    H.select_location(driver, wait, location)

    H.finish_add_cluster_after_alias(driver, wait, gateway_group=gateway_group)

    wait.until(EC.presence_of_element_located((By.XPATH, S.storage_system_row(alias))))
    H.click_when_ready(driver, wait, S.storage_system_nav_link(alias))
    H.assert_detail_location(driver, wait, location)

    assert_gateway_location(admin_ip, location)
    driver.save_screenshot(str(screenshot_dir / "add_cluster_location_done.png"))
    log.info("Storage system added with location %s: %s", location, alias)
