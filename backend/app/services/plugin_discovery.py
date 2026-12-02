"""Live discovery of IBM Storage plugin storage systems and replica pools."""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = Path(__file__).resolve().parents[2]
ROOT_VENV_PYTHON = PROJECT_ROOT / "venv" / "bin" / "python"

POOL_DETAILS_TAB = (
    "//button[contains(.,'Pool Details') or .//span[contains(.,'Pool Details')]]"
)
BACK_TO_LIST_BTN = (
    "//button[normalize-space()='BACK' or normalize-space()='Back' "
    "or contains(.,'Back to')]"
)
STORAGE_SYSTEMS_LIST_LINK = (
    "//a[contains(.,'Storage Systems') or @title='Storage Systems']"
    " | //button[contains(.,'Storage Systems')]"
    " | //*[self::span or self::div][normalize-space()='Storage Systems']"
)


def is_replica_pool_type(type_text: str) -> bool:
    """True when pool type is Replica / replicated (not Erasure)."""
    text = (type_text or "").strip().lower()
    if not text:
        return False
    if "erasure" in text:
        return False
    return "replica" in text or "replicated" in text


def extract_replica_pools_from_rows(rows: list[list[str]]) -> list[str]:
    """
    Parse Clarity-style pool table rows.

    Expected cells: Pool Name, Pool Type, ...
    Skips erasure-coded pools.
    """
    pools: list[str] = []
    for cells in rows:
        cleaned = [c.strip() for c in cells if c and c.strip()]
        if len(cleaned) < 2:
            continue
        name, ptype = cleaned[0], cleaned[1]
        if is_replica_pool_type(ptype):
            pools.append(name)
    return pools


def _has_selenium() -> bool:
    try:
        import selenium  # noqa: F401

        return True
    except ImportError:
        return False


def _ensure_project_imports() -> None:
    root = str(PROJECT_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)


def _chrome_options(headless: bool):
    import tempfile

    from selenium import webdriver

    opts = webdriver.ChromeOptions()
    opts.add_argument("--ignore-certificate-errors")
    opts.add_argument("--ignore-ssl-errors")
    # Unique profile avoids "user data directory is already in use".
    opts.add_argument(f"--user-data-dir={tempfile.mkdtemp(prefix='plugin-discovery-chrome-')}")
    if headless:
        opts.add_argument("--headless=new")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--window-size=1920,1080")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
    return opts


def _cached_chromedriver_paths() -> list[str]:
    """Newest-first chromedriver binaries under ~/.wdm (no network)."""
    home = Path.home() / ".wdm" / "drivers" / "chromedriver"
    if not home.is_dir():
        return []
    found = sorted(home.rglob("chromedriver"), key=lambda p: p.stat().st_mtime, reverse=True)
    return [str(p) for p in found if p.is_file()]


def _create_driver(headless: bool):
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service as ChromeService

    opts = _chrome_options(headless)
    errors: list[str] = []

    # Prefer version-matched cache, then Selenium Manager, then webdriver-manager.
    for candidate in _cached_chromedriver_paths():
        try:
            return webdriver.Chrome(
                service=ChromeService(executable_path=candidate),
                options=opts,
            )
        except Exception as exc:
            errors.append(f"{candidate}: {exc}")
            opts = _chrome_options(headless)

    try:
        return webdriver.Chrome(options=opts)
    except Exception as primary:
        errors.append(f"selenium-manager: {primary}")
        try:
            from webdriver_manager.chrome import ChromeDriverManager

            opts = _chrome_options(headless)
            return webdriver.Chrome(
                service=ChromeService(ChromeDriverManager().install()),
                options=opts,
            )
        except Exception as wdm_exc:
            errors.append(f"webdriver-manager: {wdm_exc}")
            raise RuntimeError(
                "Could not start Chrome WebDriver; tried cache/Selenium Manager/WDM. "
                + " | ".join(errors[-3:])
            ) from wdm_exc


def _dismiss_notifications(driver) -> None:
    from selenium.webdriver.common.by import By

    for el in driver.find_elements(
        By.XPATH, "//button[contains(@aria-label,'Close the notification')]"
    ):
        try:
            el.click()
        except Exception:
            pass


def _ensure_developer_mode(driver, wait) -> None:
    """Enable pluginDeveloperMode; wait on chrome that exists in this lab."""
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC

    from tests import plugin_selectors as S

    url = driver.current_url
    if "pluginDeveloperMode=true" not in url:
        sep = "&" if "?" in url else "?"
        driver.get(url + sep + "pluginDeveloperMode=true")
    # Lab UI often lacks global-refresh-button; wait for Menu / Storage instead.
    wait.until(
        EC.any_of(
            EC.element_to_be_clickable((By.XPATH, S.PRODUCT_MENU_BTN)),
            EC.presence_of_element_located((By.XPATH, S.STORAGE_ARIA)),
        )
    )


def _open_plugin_storage_systems(driver, wait) -> None:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.common.keys import Keys
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    from src.source import (
        PluginIframeContext,
        switch_to_default_content,
        switch_to_plugin_iframe,
    )
    from tests import plugin_selectors as S

    switch_to_default_content(driver)
    _dismiss_notifications(driver)
    wait.until(EC.element_to_be_clickable((By.XPATH, S.PRODUCT_MENU_BTN)))

    # Plugins often register a few seconds after developer mode; retry menu open.
    last_err: Exception | None = None
    for attempt in range(1, 7):
        try:
            driver.find_element(By.XPATH, S.PRODUCT_MENU_BTN).click()
            short = WebDriverWait(driver, 10)
            short.until(EC.element_to_be_clickable((By.XPATH, S.IBM_STORAGE_CEPH_MENU)))
            driver.find_element(By.XPATH, S.IBM_STORAGE_CEPH_MENU).click()
            last_err = None
            break
        except Exception as exc:
            last_err = exc
            log.info("Plugin menu attempt %s failed; retrying", attempt)
            try:
                driver.find_element(By.TAG_NAME, "body").send_keys(Keys.ESCAPE)
            except Exception:
                pass
            time.sleep(3)
    if last_err is not None:
        raise last_err

    switch_to_plugin_iframe(driver, PluginIframeContext.GENERIC, timeout_s=45)
    # ADD button XPath can miss Clarity text nodes; list chrome is enough to proceed.
    wait.until(
        EC.any_of(
            EC.presence_of_element_located((By.XPATH, "//clr-dg-row")),
            EC.presence_of_element_located((By.XPATH, "//a[@title]")),
            EC.presence_of_element_located(
                (By.XPATH, "//*[contains(.,'ADD STORAGE SYSTEM')]")
            ),
            EC.element_to_be_clickable((By.XPATH, S.ADD_STORAGE_SYSTEM_BTN)),
        )
    )


def _list_aliases(driver) -> list[str]:
    from selenium.webdriver.common.by import By

    from tests import plugin_selectors as S

    aliases: list[str] = []
    seen: set[str] = set()

    # Prefer left-nav links (stable a[@title=alias]).
    for el in driver.find_elements(By.XPATH, "//a[@title]"):
        title = (el.get_attribute("title") or "").strip()
        if not title or title.lower() in {"plugin details", "storage systems"}:
            continue
        if title not in seen:
            seen.add(title)
            aliases.append(title)

    if aliases:
        return aliases

    # Fallback: datagrid Name column (first cell).
    for row in driver.find_elements(By.XPATH, "//clr-dg-row"):
        cells = row.find_elements(By.XPATH, "./clr-dg-cell | .//clr-dg-cell")
        if not cells:
            continue
        name = (cells[0].text or "").strip().splitlines()[0].strip()
        if name and name not in seen:
            # Confirm it looks like a registered system row.
            if driver.find_elements(By.XPATH, S.storage_system_row(name)):
                seen.add(name)
                aliases.append(name)
            elif name not in seen:
                seen.add(name)
                aliases.append(name)
    return aliases


def _click_xpath(driver, wait, xpath: str) -> bool:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC

    try:
        wait.until(EC.element_to_be_clickable((By.XPATH, xpath)))
        driver.find_element(By.XPATH, xpath).click()
        return True
    except Exception:
        return False


def _return_to_storage_systems_list(driver, wait) -> None:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC

    from tests import plugin_selectors as S

    def _list_ready() -> bool:
        try:
            wait.until(
                EC.any_of(
                    EC.presence_of_element_located((By.XPATH, "//clr-dg-row")),
                    EC.presence_of_element_located((By.XPATH, "//a[@title]")),
                    EC.presence_of_element_located(
                        (By.XPATH, "//*[contains(.,'ADD STORAGE SYSTEM')]")
                    ),
                )
            )
            return True
        except Exception:
            return False

    if _click_xpath(driver, wait, BACK_TO_LIST_BTN) and _list_ready():
        return

    for xpath in (
        STORAGE_SYSTEMS_LIST_LINK,
        "//a[contains(@href,'storage') and contains(.,'Storage')]",
    ):
        if _click_xpath(driver, wait, xpath) and _list_ready():
            return

    # Last resort: re-open plugin shell.
    try:
        _ensure_developer_mode(driver, wait)
        _open_plugin_storage_systems(driver, wait)
    except Exception as exc:
        log.warning("Could not return to Storage Systems list: %s", exc)


def _scrape_replica_pools_for_alias(driver, wait, alias: str) -> list[str]:
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC

    from tests import plugin_selectors as S

    nav = S.storage_system_nav_link(alias)
    row = S.storage_system_row(alias)
    if not _click_xpath(driver, wait, nav):
        if not _click_xpath(driver, wait, row):
            log.warning("Could not open storage system %r", alias)
            return []

    # Error-state detail pages only expose BACK/RETRY/DELETE — skip quietly.
    try:
        wait.until(
            EC.any_of(
                EC.presence_of_element_located((By.XPATH, POOL_DETAILS_TAB)),
                EC.presence_of_element_located((By.XPATH, BACK_TO_LIST_BTN)),
                EC.presence_of_element_located(
                    (By.XPATH, "//*[contains(.,'Error loading')]")
                ),
            )
        )
    except Exception:
        pass

    if not _click_xpath(driver, wait, POOL_DETAILS_TAB):
        log.info("Pool Details unavailable for %r (system may be in error)", alias)
        return []

    try:
        wait.until(EC.presence_of_element_located((By.XPATH, "//clr-dg-row")))
    except Exception:
        log.info("No pool rows for %r", alias)
        return []

    table_rows: list[list[str]] = []
    for row_el in driver.find_elements(By.XPATH, "//clr-dg-row"):
        cells = [
            (c.text or "").strip()
            for c in row_el.find_elements(By.XPATH, "./clr-dg-cell | .//clr-dg-cell")
        ]
        table_rows.append(cells)

    # Prefer cells matching replica-type xpath when present.
    replica_names: list[str] = []
    try:
        for cell in driver.find_elements(By.XPATH, S.POOL_TYPE_REPLICA_XPATH):
            row_el = cell.find_element(By.XPATH, "./ancestor::clr-dg-row[1]")
            name_cells = row_el.find_elements(
                By.XPATH, "./clr-dg-cell | .//clr-dg-cell"
            )
            if name_cells:
                name = (name_cells[0].text or "").strip().splitlines()[0].strip()
                if name and name not in replica_names:
                    replica_names.append(name)
    except Exception:
        pass

    if replica_names:
        return replica_names
    return extract_replica_pools_from_rows(table_rows)


def scrape_storage_systems() -> list[dict[str, Any]]:
    """Selenium scrape: login → plugin list → per-system Pool Details (replica only)."""
    _ensure_project_imports()

    from selenium.webdriver.support.ui import WebDriverWait

    from src.auth import login_vsphere
    from src.config import get_settings

    settings = get_settings()
    driver = None
    results: list[dict[str, Any]] = []

    try:
        driver = _create_driver(headless=settings.headless)
        login_vsphere(driver, settings)
        wait = WebDriverWait(driver, 60)
        _ensure_developer_mode(driver, wait)
        time.sleep(5)  # allow remote plugins to register in the product menu
        _open_plugin_storage_systems(driver, wait)

        aliases = _list_aliases(driver)
        log.info("Discovered storage system aliases: %s", aliases)

        for alias in aliases:
            pools: list[str] = []
            try:
                pools = _scrape_replica_pools_for_alias(driver, wait, alias)
            except Exception as exc:
                log.warning("Failed scraping pools for %r: %s", alias, exc)
            results.append({"alias": alias, "replica_pools": pools})
            try:
                _return_to_storage_systems_list(driver, wait)
            except Exception as exc:
                log.warning("Return to list after %r failed: %s", alias, exc)
                try:
                    _ensure_developer_mode(driver, wait)
                    _open_plugin_storage_systems(driver, wait)
                except Exception:
                    try:
                        _open_plugin_storage_systems(driver, wait)
                    except Exception:
                        pass

        return results
    finally:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass


def _subprocess_scrape() -> list[dict[str, Any]]:
    """Run scrape under project root venv (has Selenium)."""
    if not ROOT_VENV_PYTHON.is_file():
        raise RuntimeError(f"Root venv python not found: {ROOT_VENV_PYTHON}")

    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        [str(PROJECT_ROOT), str(BACKEND_ROOT), env.get("PYTHONPATH", "")]
    )
    # Ensure child loads project-root .env via src.config (cwd = project root).
    code = (
        "import json;"
        "from app.services.plugin_discovery import scrape_storage_systems;"
        "print(json.dumps(scrape_storage_systems()))"
    )
    proc = subprocess.run(
        [str(ROOT_VENV_PYTHON), "-c", code],
        cwd=str(PROJECT_ROOT),
        capture_output=True,
        text=True,
        env=env,
        timeout=360,
    )
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout or "plugin discovery subprocess failed").strip()
        # Never echo credentials if somehow present in stderr noise.
        raise RuntimeError(err[-2000:])
    stdout = (proc.stdout or "").strip()
    if not stdout:
        return []
    # Subprocess may log to stdout; take the last JSON line.
    for line in reversed(stdout.splitlines()):
        line = line.strip()
        if line.startswith("["):
            return json.loads(line)
    return json.loads(stdout)


def discover_storage_systems() -> list[dict[str, Any]]:
    """
    Return ``[{alias, replica_pools}, ...]`` from the live plugin UI.

    Uses in-process Selenium when available; otherwise shells out to
    ``./venv/bin/python`` (project root) so the backend API venv need not
    install Selenium.
    """
    if _has_selenium():
        return scrape_storage_systems()
    return _subprocess_scrape()
