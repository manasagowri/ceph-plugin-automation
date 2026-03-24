"""vSphere plugin UI: developer mode and sandbox iframe switching."""

from __future__ import annotations

import logging
from enum import Enum

from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

log = logging.getLogger(__name__)


class PluginIframeContext(str, Enum):
    """Where the plugin-iframe lives in the DOM."""

    MODAL = "modal"
    """Dialogs such as delete confirm: ``modal-body`` wrapping ``plugin-iframe``."""

    DATASTORE_SNAPSHOTS = "datastore_snapshots"
    """Embedded Datastore Snapshots view: class contains ``datastoreSnapshots``."""

    GENERIC = "generic"
    """First ``plugin-iframe`` on the page (use when no tighter selector applies)."""


_SHADOW_IFRAME_SELECTOR = ".sandbox-iframe"
_XPATH = {
    PluginIframeContext.MODAL: "//div[contains(@class,'modal-body')]//plugin-iframe",
    PluginIframeContext.DATASTORE_SNAPSHOTS: "//plugin-iframe[contains(@class,'datastoreSnapshots')]",
    PluginIframeContext.GENERIC: "//plugin-iframe",
}


def open_in_developer_mode(driver: WebDriver, timeout_s: int = 30) -> None:
    url = driver.current_url
    if "pluginDeveloperMode=true" in url:
        return
    sep = "&" if "?" in url else "?"
    driver.get(url + sep + "pluginDeveloperMode=true")
    WebDriverWait(driver, timeout_s).until(
        EC.presence_of_element_located((By.XPATH, "//clr-icon[@data-test-id='global-refresh-button']"))
    )


def switch_to_plugin_iframe(
    driver: WebDriver,
    context: PluginIframeContext = PluginIframeContext.MODAL,
    timeout_s: int = 25,
) -> None:
    driver.switch_to.default_content()
    wait = WebDriverWait(driver, timeout_s)
    host = wait.until(EC.presence_of_element_located((By.XPATH, _XPATH[context])))

    def iframe_in_shadow(_driver: WebDriver):
        try:
            return host.shadow_root.find_element(By.CSS_SELECTOR, _SHADOW_IFRAME_SELECTOR)
        except Exception:
            return False

    iframe = wait.until(iframe_in_shadow)
    driver.switch_to.frame(iframe)
    log.debug("Switched to plugin iframe (%s)", context.value)


def switch_to_default_content(driver: WebDriver) -> None:
    driver.switch_to.default_content()


# Backward-compatible names used by older scripts
def openInDeveloperMode(driver: WebDriver, timeout_s: int = 30) -> None:
    open_in_developer_mode(driver, timeout_s=timeout_s)


def switchToIframe(driver: WebDriver, forModal: bool = False) -> None:
    ctx = PluginIframeContext.MODAL if forModal else PluginIframeContext.DATASTORE_SNAPSHOTS
    switch_to_plugin_iframe(driver, context=ctx)
