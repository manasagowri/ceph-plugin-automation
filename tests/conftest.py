"""Pytest fixtures: Chrome, settings, vSphere login."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from webdriver_manager.chrome import ChromeDriverManager

from src.auth import login_vsphere, login_vsphere_alt
from src.config import Settings, get_settings
from src.test_case_config import load_case_yaml_for_module

log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def settings() -> Settings:
    return get_settings()


@pytest.fixture
def chrome_options(request: pytest.FixtureRequest, settings: Settings) -> webdriver.ChromeOptions:
    opts = webdriver.ChromeOptions()
    opts.add_argument("--ignore-certificate-errors")
    opts.add_argument("--ignore-ssl-errors")
    headless = settings.headless
    marker = request.node.get_closest_marker("headless")
    if marker:
        headless = True
    if headless:
        opts.add_argument("--headless=new")
        opts.add_argument("--disable-gpu")
        opts.add_argument("--window-size=1920,1080")
        opts.add_argument("--no-sandbox")
        opts.add_argument("--disable-dev-shm-usage")
    return opts


@pytest.fixture
def driver(chrome_options: webdriver.ChromeOptions) -> webdriver.Chrome:
    service = Service(ChromeDriverManager().install())
    d = webdriver.Chrome(service=service, options=chrome_options)
    try:
        yield d
    finally:
        d.quit()


@pytest.fixture
def vsphere_driver(driver: webdriver.Chrome, settings: Settings) -> webdriver.Chrome:
    login_vsphere(driver, settings)
    yield driver


@pytest.fixture
def vsphere_driver_alt(driver: webdriver.Chrome, settings: Settings) -> webdriver.Chrome:
    if not settings.alt_username or not settings.alt_password:
        pytest.skip("Set VSPHERE_ALT_USERNAME and VSPHERE_ALT_PASSWORD for this test.")
    login_vsphere_alt(driver, settings)
    yield driver


@pytest.fixture
def screenshot_dir() -> Path:
    p = PROJECT_ROOT / "screenshots"
    p.mkdir(parents=True, exist_ok=True)
    return p


@pytest.fixture(autouse=True)
def _require_sibling_case_yaml(request: pytest.FixtureRequest) -> None:
    """Every ``test_*.py`` must have a matching ``test_*.yaml`` next to it."""
    mod_file = getattr(request.module, "__file__", None)
    if not mod_file:
        return
    path = Path(mod_file)
    if path.name == "conftest.py" or not path.name.startswith("test_"):
        return
    yaml_path = path.with_suffix(".yaml")
    if not yaml_path.is_file():
        pytest.fail(f"Missing case YAML (same basename as test module): {yaml_path}")


@pytest.fixture
def case_config(request: pytest.FixtureRequest) -> dict:
    """YAML with the same basename as the test module (e.g. ``test_foo.py`` → ``test_foo.yaml``)."""
    return load_case_yaml_for_module(request.module.__file__)
