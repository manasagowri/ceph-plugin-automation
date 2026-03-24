"""Helpers for paginated Clarity grids inside the plugin iframe."""

from __future__ import annotations

import logging

from selenium.common.exceptions import NoSuchElementException, TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

log = logging.getLogger(__name__)


def find_snap_row_across_pages(driver: WebDriver, snapshot_name: str, wait_s: int = 25):
    """Return a clickable row container for ``snapshot_name``, advancing grid pages if needed."""
    wait = WebDriverWait(driver, wait_s)
    while True:
        try:
            wait.until(
                EC.element_to_be_clickable(
                    (By.XPATH, f"//clr-dg-cell[normalize-space()='{snapshot_name}']/../../..//div")
                )
            )
            return driver.find_element(
                By.XPATH, f"//clr-dg-cell[normalize-space()='{snapshot_name}']/../../..//div"
            )
        except (TimeoutException, NoSuchElementException):
            try:
                nxt = WebDriverWait(driver, wait_s).until(
                    EC.element_to_be_clickable((By.XPATH, "//button[@aria-label='Next Page']"))
                )
                nxt.click()
            except (TimeoutException, NoSuchElementException) as e:
                log.warning("Snapshot %s not found after paging: %s", snapshot_name, e)
                raise
