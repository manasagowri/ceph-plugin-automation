"""vSphere Client login."""

from __future__ import annotations

import logging

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.expected_conditions import any_of
from selenium.webdriver.support.ui import WebDriverWait

from src.config import Settings

log = logging.getLogger(__name__)


def login_vsphere(driver: WebDriver, settings: Settings) -> None:
    driver.get(settings.vsphere_url)
    driver.maximize_window()
    wait = WebDriverWait(driver, settings.login_timeout_s)
    wait.until(EC.presence_of_element_located((By.ID, "username")))
    driver.find_element(By.ID, "username").send_keys(settings.vsphere_username)
    driver.find_element(By.ID, "password").send_keys(settings.vsphere_password)
    driver.find_element(By.XPATH, "//*[@id='submit']").click()
    wait.until(
        any_of(
            EC.presence_of_element_located((By.XPATH, "//button[@aria-label='Storage']")),
            EC.presence_of_element_located((By.XPATH, "//*[@id='clr-tab-link-16']")),
        )
    )
    log.info("Logged in to vSphere Client")


def login_vsphere_alt(driver: WebDriver, settings: Settings) -> None:
    if not settings.alt_username or not settings.alt_password:
        raise RuntimeError("Set VSPHERE_ALT_USERNAME and VSPHERE_ALT_PASSWORD for this test.")
    driver.get(settings.vsphere_url)
    driver.maximize_window()
    wait = WebDriverWait(driver, settings.login_timeout_s)
    wait.until(EC.presence_of_element_located((By.ID, "username")))
    driver.find_element(By.ID, "username").send_keys(settings.alt_username)
    driver.find_element(By.ID, "password").send_keys(settings.alt_password)
    driver.find_element(By.XPATH, "//*[@id='submit']").click()
    wait.until(EC.presence_of_element_located((By.XPATH, "//*[@id='clr-tab-link-16']")))
    log.info("Logged in with alternate vSphere user")
