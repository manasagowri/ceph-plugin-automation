"""Shared navigation into Storage inventory and Datastore Snapshots iframe."""

from __future__ import annotations

import logging

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from src.source import openInDeveloperMode, switchToIframe
from tests import plugin_selectors as S

log = logging.getLogger(__name__)


def open_storage_tab(driver: WebDriver, wait: WebDriverWait) -> None:
    wait.until(
        EC.any_of(
            EC.presence_of_element_located((By.XPATH, S.STORAGE_ARIA)),
            EC.presence_of_element_located((By.XPATH, S.STORAGE_TAB)),
        )
    )
    wait.until(EC.element_to_be_clickable((By.XPATH, S.STORAGE_TAB)))
    driver.find_element(By.XPATH, S.STORAGE_TAB).click()


def expand_host_and_datacenter(
    driver: WebDriver, wait: WebDriverWait, host: str, datacenter: str
) -> None:
    tree = S.STORAGE_TREE
    wait.until(
        EC.element_to_be_clickable((By.XPATH, f"{tree}//*//div[contains(.,'{host}')]/../../button"))
    )
    driver.find_element(By.XPATH, f"{tree}//*//div[contains(.,'{host}')]/../../button").click()
    wait.until(
        EC.element_to_be_clickable(
            (By.XPATH, f"{tree}//*//div[contains(.,'{datacenter}')]/../../button")
        )
    )
    driver.find_element(
        By.XPATH, f"{tree}//*//div[contains(.,'{datacenter}')]/../../button"
    ).click()


def select_datastore(driver: WebDriver, wait: WebDriverWait, datastore_name: str) -> None:
    openInDeveloperMode(driver)
    wait.until(EC.element_to_be_clickable((By.XPATH, f"//div[@title='{datastore_name}']")))
    driver.find_element(By.XPATH, f"//div[@title='{datastore_name}']").click()


def open_datastore_snapshots_iframe(driver: WebDriver, wait: WebDriverWait) -> WebDriverWait:
    wait.until(EC.element_to_be_clickable((By.XPATH, S.CONFIGURE)))
    driver.find_element(By.XPATH, S.CONFIGURE).click()
    wait.until(EC.element_to_be_clickable((By.XPATH, S.DATASTORE_SNAPSHOTS_TAB)))
    driver.find_element(By.XPATH, S.DATASTORE_SNAPSHOTS_TAB).click()
    switchToIframe(driver, True)
    return WebDriverWait(driver, 25)


def goto_datastore_snapshots(
    driver: WebDriver,
    host: str,
    datacenter: str,
    datastore_name: str,
    timeout: int = 45,
) -> WebDriverWait:
    wait = WebDriverWait(driver, timeout)
    open_storage_tab(driver, wait)
    expand_host_and_datacenter(driver, wait, host, datacenter)
    select_datastore(driver, wait, datastore_name)
    return open_datastore_snapshots_iframe(driver, wait)