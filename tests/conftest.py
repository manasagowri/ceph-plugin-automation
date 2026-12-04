"""Pytest fixtures: browser driver, settings, vSphere login."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Generator

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.firefox.service import Service as FirefoxService
from selenium.webdriver.edge.service import Service as EdgeService
from webdriver_manager.chrome import ChromeDriverManager
from webdriver_manager.firefox import GeckoDriverManager
from webdriver_manager.microsoft import EdgeChromiumDriverManager

from src.auth import login_vsphere, login_vsphere_alt
from src.config import Settings, get_settings
from src.test_case_config import load_case_config_for_module

log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


# ─── CLI options ──────────────────────────────────────────────────────────────

def pytest_addoption(parser: pytest.Parser) -> None:
    """Extra command-line options exposed by this project."""
    parser.addoption(
        "--browser",
        action="store",
        default=None,
        choices=["chrome", "firefox", "edge"],
        help="Browser to use for Selenium tests (default: chrome). "
             "Can also be set via the SELENIUM_BROWSER env var.",
    )
    parser.addoption(
        "--headless",
        action="store_true",
        default=False,
        help="Run browser in headless mode. "
             "Can also be set via VSPHERE_HEADLESS=1 in .env.",
    )


def _requested_browser(request: pytest.FixtureRequest) -> str:
    """Return the browser name from --browser flag, env var, or default 'chrome'."""
    import os
    cli = request.config.getoption("--browser", default=None)
    env = os.environ.get("SELENIUM_BROWSER", "").strip().lower()
    return cli or env or "chrome"


def _is_headless(request: pytest.FixtureRequest, settings: Settings) -> bool:
    """
    Headless if any of:
      - --headless CLI flag was passed
      - @pytest.mark.headless on the test
      - settings.headless (VSPHERE_HEADLESS=1 in .env)
    """
    if request.config.getoption("--headless", default=False):
        return True
    if request.node.get_closest_marker("headless"):
        return True
    return settings.headless


# ─── Fixtures ─────────────────────────────────────────────────────────────────

@pytest.fixture(scope="session")
def settings() -> Settings:
    return get_settings()


@pytest.fixture
def driver(request: pytest.FixtureRequest, settings: Settings) -> Generator[webdriver.Remote, None, None]:
    """
    Yield a Selenium WebDriver for the requested browser.

    Browser selection priority (highest first):
      1. --browser CLI flag
      2. SELENIUM_BROWSER environment variable
      3. Default: chrome
    """
    browser = _requested_browser(request)
    headless = _is_headless(request, settings)
    d: webdriver.Remote

    if browser == "chrome":
        opts = webdriver.ChromeOptions()
        opts.add_argument("--ignore-certificate-errors")
        opts.add_argument("--ignore-ssl-errors")
        if headless:
            opts.add_argument("--headless=new")
            opts.add_argument("--disable-gpu")
            opts.add_argument("--window-size=1920,1080")
            opts.add_argument("--no-sandbox")
            opts.add_argument("--disable-dev-shm-usage")
        d = webdriver.Chrome(service=ChromeService(ChromeDriverManager().install()), options=opts)

    elif browser == "firefox":
        opts = webdriver.FirefoxOptions()
        opts.add_argument("--ignore-certificate-errors")
        if headless:
            opts.add_argument("--headless")
            opts.add_argument("--width=1920")
            opts.add_argument("--height=1080")
        d = webdriver.Firefox(service=FirefoxService(GeckoDriverManager().install()), options=opts)

    elif browser == "edge":
        opts = webdriver.EdgeOptions()
        opts.add_argument("--ignore-certificate-errors")
        opts.add_argument("--ignore-ssl-errors")
        if headless:
            opts.add_argument("--headless=new")
            opts.add_argument("--disable-gpu")
            opts.add_argument("--window-size=1920,1080")
        d = webdriver.Edge(service=EdgeService(EdgeChromiumDriverManager().install()), options=opts)

    else:
        raise ValueError(f"Unknown browser: {browser!r}")

    log.info("Browser: %s | headless: %s", browser, headless)
    try:
        yield d
    finally:
        d.quit()


@pytest.fixture
def vsphere_driver(driver: webdriver.Remote, settings: Settings) -> Generator[webdriver.Remote, None, None]:
    login_vsphere(driver, settings)
    yield driver


@pytest.fixture
def vsphere_driver_alt(driver: webdriver.Remote, settings: Settings) -> Generator[webdriver.Remote, None, None]:
    if not settings.alt_username or not settings.alt_password:
        pytest.skip("Set VSPHERE_ALT_USERNAME and VSPHERE_ALT_PASSWORD for this test.")
    login_vsphere_alt(driver, settings)
    yield driver


@pytest.fixture
def screenshot_dir() -> Path:
    import os
    override = os.environ.get("SCREENSHOT_DIR", "").strip()
    p = Path(override) if override else PROJECT_ROOT / "screenshots"
    p.mkdir(parents=True, exist_ok=True)
    return p


@pytest.fixture(autouse=True)
def _require_sibling_case_yaml(request: pytest.FixtureRequest) -> None:
    """Every ``test_*.py`` must have a matching ``test_*.yaml`` next to it."""
    mod_file = getattr(request.module, "__file__", None)
    if not mod_file:
        return
    path = Path(mod_file)
    if "unit" in path.parts:
        return
    if path.name == "conftest.py" or not path.name.startswith("test_"):
        return
    yaml_path = path.with_suffix(".yaml")
    if not yaml_path.is_file():
        pytest.fail(f"Missing case YAML (same basename as test module): {yaml_path}")


@pytest.fixture
def case_config(request: pytest.FixtureRequest) -> dict:
    """Sibling YAML for the test module, merged with optional ``CASE_CONFIG_OVERRIDE`` file."""
    return load_case_config_for_module(request.module.__file__)
