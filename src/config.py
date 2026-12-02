"""Load settings from environment (.env supported via python-dotenv)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

try:
    from dotenv import load_dotenv
except ImportError:  # pragma: no cover

    def load_dotenv(*_a, **_k):
        return False


def _project_root() -> Path:
    return Path(__file__).resolve().parent.parent


def load_env() -> None:
    load_dotenv(_project_root() / ".env")


@dataclass(frozen=True)
class Settings:
    vsphere_url: str
    vsphere_username: str
    vsphere_password: str
    vsphere_host_label: str
    datacenter: str
    headless: bool
    login_timeout_s: int
    # Optional alternate account (e.g. datastore scale delete tests)
    alt_username: str | None
    alt_password: str | None
    # Ceph cluster credentials for Add Storage System wizard
    plugin_cluster_username: str | None
    plugin_cluster_password: str | None


def get_settings() -> Settings:
    load_env()
    url = os.environ.get("VSPHERE_URL", "").strip()
    user = os.environ.get("VSPHERE_USERNAME", "").strip()
    password = os.environ.get("VSPHERE_PASSWORD", "").strip()
    if not url or not user or not password:
        raise RuntimeError(
            "Missing credentials: set VSPHERE_URL, VSPHERE_USERNAME, and VSPHERE_PASSWORD "
            "(e.g. in a .env file — see .env.example)."
        )
    host_label = os.environ.get("VSPHERE_HOST_LABEL", "").strip()
    if not host_label:
        from urllib.parse import urlparse

        netloc = urlparse(url).netloc
        host_label = netloc.split(":")[0] if netloc else ""

    datacenter = os.environ.get("VSPHERE_DATACENTER", "Datacenter").strip()
    headless = os.environ.get("VSPHERE_HEADLESS", "").lower() in ("1", "true", "yes")
    login_timeout_s = int(os.environ.get("VSPHERE_LOGIN_TIMEOUT", "120"))

    alt_u = os.environ.get("VSPHERE_ALT_USERNAME", "").strip() or None
    alt_p = os.environ.get("VSPHERE_ALT_PASSWORD", "").strip() or None
    plugin_u = os.environ.get("PLUGIN_CLUSTER_USERNAME", "").strip() or None
    plugin_p = os.environ.get("PLUGIN_CLUSTER_PASSWORD", "").strip() or None

    return Settings(
        vsphere_url=url,
        vsphere_username=user,
        vsphere_password=password,
        vsphere_host_label=host_label,
        datacenter=datacenter,
        headless=headless,
        login_timeout_s=login_timeout_s,
        alt_username=alt_u,
        alt_password=alt_p,
        plugin_cluster_username=plugin_u,
        plugin_cluster_password=plugin_p,
    )
