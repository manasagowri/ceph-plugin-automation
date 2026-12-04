"""Shared Selenium helpers for location-awareness plugin tests."""

from __future__ import annotations

import logging
import os
import time

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import Select, WebDriverWait

from src.source import (
    PluginIframeContext,
    switch_to_default_content,
    switch_to_plugin_iframe,
)
from tests import plugin_selectors as S

log = logging.getLogger(__name__)


def dismiss_notifications(driver: WebDriver) -> None:
    for el in driver.find_elements(
        By.XPATH, "//button[contains(@aria-label,'Close the notification')]"
    ):
        try:
            el.click()
        except Exception:
            pass


def open_plugin_storage_systems(driver: WebDriver, wait: WebDriverWait) -> None:
    """Menu → IBM Storage Ceph → generic plugin iframe (Storage Systems list)."""
    switch_to_default_content(driver)
    dismiss_notifications(driver)
    wait.until(EC.element_to_be_clickable((By.XPATH, S.PRODUCT_MENU_BTN)))
    driver.find_element(By.XPATH, S.PRODUCT_MENU_BTN).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, S.IBM_STORAGE_CEPH_MENU)))
    driver.find_element(By.XPATH, S.IBM_STORAGE_CEPH_MENU).click()
    switch_to_plugin_iframe(driver, PluginIframeContext.GENERIC, timeout_s=45)
    wait.until(EC.element_to_be_clickable((By.XPATH, S.ADD_STORAGE_SYSTEM_BTN)))


def fill(driver: WebDriver, xpath: str, value: str) -> None:
    el = driver.find_element(By.XPATH, xpath)
    el.clear()
    el.send_keys(value)


def click_when_ready(driver: WebDriver, wait: WebDriverWait, xpath: str) -> None:
    wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
    driver.find_element(By.XPATH, xpath).click()


def click_next_or_finish(driver: WebDriver, wait: WebDriverWait) -> None:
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
    click_when_ready(driver, wait, S.ADD_CLUSTER_FINISH_BTN)


def plugin_cluster_creds(settings) -> tuple[str, str]:
    username = (
        (os.environ.get("PLUGIN_CLUSTER_USERNAME") or "").strip()
        or (settings.plugin_cluster_username or "")
    )
    password = (
        (os.environ.get("PLUGIN_CLUSTER_PASSWORD") or "").strip()
        or (settings.plugin_cluster_password or "")
    )
    if not username or not password:
        raise RuntimeError(
            "Set PLUGIN_CLUSTER_USERNAME and PLUGIN_CLUSTER_PASSWORD in .env"
        )
    return username, password


def select_location(driver: WebDriver, wait: WebDriverWait, location: str) -> None:
    """Open location control and choose ``location`` (select or Clarity dropdown)."""
    wait.until(EC.presence_of_element_located((By.XPATH, S.ADD_CLUSTER_LOCATION_SELECT)))
    controls = driver.find_elements(By.XPATH, S.ADD_CLUSTER_LOCATION_SELECT)
    if not controls:
        raise AssertionError("Location control not found on Add/Edit Cluster form")
    control = controls[0]
    tag = (control.tag_name or "").lower()
    if tag == "select":
        Select(control).select_by_visible_text(location)
        return
    # Input / custom dropdown: click then pick option.
    wait.until(EC.element_to_be_clickable(control))
    control.click()
    opt = S.location_option(location)
    wait.until(EC.element_to_be_clickable((By.XPATH, opt)))
    driver.find_element(By.XPATH, opt).click()


def clear_location(driver: WebDriver, wait: WebDriverWait) -> None:
    """Clear the location field when the UI exposes a clear control or empty option."""
    clears = driver.find_elements(By.XPATH, S.ADD_CLUSTER_LOCATION_CLEAR_BTN)
    if clears:
        wait.until(EC.element_to_be_clickable(clears[0]))
        clears[0].click()
        return
    selects = driver.find_elements(By.XPATH, "//select[@name='location' or @formcontrolname='location']")
    if selects:
        select = Select(selects[0])
        # Prefer blank / placeholder option when present.
        for opt in select.options:
            text = (opt.text or "").strip()
            value = (opt.get_attribute("value") or "").strip()
            if not text or not value or text.lower() in ("none", "select", "—", "-"):
                select.select_by_visible_text(opt.text)
                return
        raise AssertionError("No empty option available to clear location")
    raise AssertionError("No clear control found for location field")


def assert_detail_location(
    driver: WebDriver, wait: WebDriverWait, location: str | None
) -> None:
    """Assert cluster detail shows ``location``, or no site value when None."""
    if location:
        xpath = S.cluster_detail_location(location)
        wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
        return
    # Soft check: Location label may exist with empty value; fail only if a site
    # appears on an element matched as the location control/label.
    time.sleep(1)
    detail = driver.find_elements(By.XPATH, S.cluster_detail_location(None))
    for el in detail:
        text = (el.text or "").strip().lower()
        if "site-a" in text or "site-b" in text:
            raise AssertionError(f"Detail still shows a site location: {el.text!r}")


def fill_add_cluster_connect(
    driver: WebDriver,
    wait: WebDriverWait,
    *,
    management_ip: str,
    username: str,
    password: str,
) -> None:
    wait.until(EC.presence_of_element_located((By.XPATH, S.ADD_CLUSTER_MGMT_IP_INPUT)))
    fill(driver, S.ADD_CLUSTER_MGMT_IP_INPUT, management_ip)
    fill(driver, S.ADD_CLUSTER_USERNAME_INPUT, username)
    fill(driver, S.ADD_CLUSTER_PASSWORD_INPUT, password)
    click_when_ready(driver, wait, S.ADD_CLUSTER_VALIDATE_BTN)


def finish_add_cluster_after_alias(
    driver: WebDriver,
    wait: WebDriverWait,
    *,
    gateway_group: str,
) -> None:
    """From alias step onward: NEXT → gateway → pools → FINISH."""
    click_next_or_finish(driver, wait)
    wait.until(EC.element_to_be_clickable((By.XPATH, S.gateway_group_row(gateway_group))))
    driver.find_element(By.XPATH, S.gateway_group_row(gateway_group)).click()
    click_next_or_finish(driver, wait)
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
    click_next_or_finish(driver, wait)
    click_when_ready(driver, wait, S.ADD_CLUSTER_FINISH_BTN)


def create_datastore_flow(
    driver: WebDriver,
    wait: WebDriverWait,
    *,
    alias: str,
    pool_name: str,
    datastore_name: str,
    size_gb: str,
) -> None:
    """Open Create Datastore for ``alias`` and submit name/size/pool."""
    click_when_ready(driver, wait, S.storage_system_nav_link(alias))
    click_when_ready(driver, wait, S.CREATE_DATASTORE_BTN)
    wait.until(
        EC.element_to_be_clickable((By.XPATH, S.create_datastore_pool_row(pool_name)))
    )
    driver.find_element(By.XPATH, S.create_datastore_pool_row(pool_name)).click()
    name_inputs = driver.find_elements(By.XPATH, S.CREATE_DATASTORE_NAME_INPUT)
    if not name_inputs:
        click_next_or_finish(driver, wait)
    wait.until(EC.presence_of_element_located((By.XPATH, S.CREATE_DATASTORE_NAME_INPUT)))
    fill(driver, S.CREATE_DATASTORE_NAME_INPUT, datastore_name)
    wait.until(EC.presence_of_element_located((By.XPATH, S.CREATE_DATASTORE_SIZE_INPUT)))
    fill(driver, S.CREATE_DATASTORE_SIZE_INPUT, str(size_gb))
    click_when_ready(driver, wait, S.ADD_CLUSTER_FINISH_BTN)
