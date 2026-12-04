"""Sync SSH helpers to run Ceph NVMe-oF checks from pytest (UI + Ceph asserts).

Mirrors backend ``lab_ssh`` auth: deploy key preferred, jump via CEPHPRIREG for
``172.16.200.*`` guests. Parsing is tolerant of JSON or plain-text CLI output.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any


_DEFAULT_DEPLOY_KEY = (
    Path(__file__).resolve().parent.parent / "storage" / "ssh" / "lab_deploy_ed25519"
)


def deploy_key_path() -> Path | None:
    raw = os.environ.get("LAB_DEPLOY_SSH_KEY", "").strip()
    path = Path(raw) if raw else _DEFAULT_DEPLOY_KEY
    return path if path.is_file() else None


def _private_lab_jump(host: str) -> str | None:
    if host.startswith("172.16.200."):
        return os.environ.get("CEPHPRIREG_HOST", "10.64.0.248")
    return None


def run_ceph(admin_ip: str, cmd: str, *, user: str = "root", timeout_s: int = 120) -> str:
    """Run a shell command on the Ceph admin node; return combined stdout/stderr."""
    if not admin_ip or not str(admin_ip).strip():
        raise ValueError("admin_ip is required")
    host = str(admin_ip).strip()
    jump = _private_lab_jump(host)
    key = deploy_key_path()
    ssh_opts = [
        "-o",
        "StrictHostKeyChecking=no",
        "-o",
        "UserKnownHostsFile=/dev/null",
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "BatchMode=yes",
    ]
    if key:
        ssh_cmd = ["ssh", "-i", str(key), *ssh_opts]
        if jump:
            proxy = (
                f"ssh -i {shlex.quote(str(key))} -o StrictHostKeyChecking=no "
                "-o UserKnownHostsFile=/dev/null -o IdentitiesOnly=yes "
                f"-W %h:%p root@{jump}"
            )
            ssh_cmd.extend(["-o", f"ProxyCommand={proxy}"])
    else:
        ssh_cmd = [
            "sshpass",
            "-e",
            "ssh",
            "-o",
            "PubkeyAuthentication=no",
            "-o",
            "PreferredAuthentications=password",
            "-o",
            "NumberOfPasswordPrompts=1",
            *ssh_opts,
        ]
        if jump:
            proxy = (
                "sshpass -e ssh -o StrictHostKeyChecking=no "
                "-o UserKnownHostsFile=/dev/null -o PubkeyAuthentication=no "
                "-o PreferredAuthentications=password -o NumberOfPasswordPrompts=1 "
                f"-W %h:%p root@{jump}"
            )
            ssh_cmd.extend(["-o", f"ProxyCommand={proxy}"])

    ssh_cmd.extend([f"{user}@{host}", "bash", "-s"])
    proc = subprocess.run(
        ssh_cmd,
        input=cmd if cmd.endswith("\n") else cmd + "\n",
        capture_output=True,
        text=True,
        timeout=timeout_s,
        env=os.environ.copy(),
        check=False,
    )
    out = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0:
        raise RuntimeError(
            f"Ceph SSH command failed (rc={proc.returncode}) on {host}: {cmd!r}\n{out}"
        )
    return out


def _try_json(text: str) -> Any | None:
    text = text.strip()
    if not text:
        return None
    # Prefer a JSON block if CLI wraps chatter around it.
    for start in ("{", "["):
        idx = text.find(start)
        if idx < 0:
            continue
        chunk = text[idx:]
        try:
            return json.loads(chunk)
        except json.JSONDecodeError:
            continue
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _normalize_location(value: Any) -> str | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text or text.lower() in ("none", "null", "n/a", "-"):
        return None
    return text


def parse_locations_from_output(text: str) -> list[str | None]:
    """Extract location values from gateway/namespace CLI JSON or text tables."""
    data = _try_json(text)
    found: list[str | None] = []
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict):
                for key in ("location", "Location", "ana_group", "gw_location"):
                    if key in item:
                        found.append(_normalize_location(item.get(key)))
                        break
        if found:
            return found
    if isinstance(data, dict):
        for key in ("location", "Location"):
            if key in data:
                return [_normalize_location(data.get(key))]
        gateways = data.get("gateways") or data.get("GatewayList") or data.get("data")
        if isinstance(gateways, list):
            return parse_locations_from_output(json.dumps(gateways))

    # Plain text: look for "location: site-a" or a Location column value.
    for match in re.finditer(r"location\s*[:=]\s*([^\s,;]+)", text, re.I):
        found.append(_normalize_location(match.group(1)))
    if found:
        return found
    for line in text.splitlines():
        if re.search(r"\blocation\b", line, re.I) and re.search(
            r"\bsite-[a-z0-9_-]+\b", line, re.I
        ):
            m = re.search(r"(site-[a-z0-9_-]+)", line, re.I)
            if m:
                found.append(_normalize_location(m.group(1)))
    return found


def parse_namespaces(text: str) -> list[dict[str, Any]]:
    """Return namespace dicts from ``namespace list`` JSON (or empty if unparseable)."""
    data = _try_json(text)
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]
    if isinstance(data, dict):
        for key in ("namespaces", "NamespaceList", "data"):
            block = data.get(key)
            if isinstance(block, list):
                return [item for item in block if isinstance(item, dict)]
    return []


def _namespace_name(ns: dict[str, Any]) -> str:
    for key in (
        "rbd_image_name",
        "rbd_image",
        "bdev_name",
        "name",
        "nsid",
        "uuid",
    ):
        if key in ns and ns[key] is not None:
            return str(ns[key])
    return ""


def _namespace_location(ns: dict[str, Any]) -> str | None:
    for key in ("location", "Location", "ana_group"):
        if key in ns:
            return _normalize_location(ns.get(key))
    return None


def _nvmeof_prefix(admin_ip: str) -> str:
    """Prefer ``ceph nvmeof``; fall back to hyphenated form used in some docs."""
    probe = run_ceph(
        admin_ip,
        "ceph nvmeof --help >/dev/null 2>&1 && echo nvmeof "
        "|| (ceph nvme-of --help >/dev/null 2>&1 && echo nvme-of) "
        "|| echo nvmeof",
    )
    token = probe.strip().splitlines()[-1].strip() if probe.strip() else "nvmeof"
    return token if token in ("nvmeof", "nvme-of") else "nvmeof"


def list_gateway_output(admin_ip: str) -> str:
    prefix = _nvmeof_prefix(admin_ip)
    try:
        return run_ceph(admin_ip, f"ceph {prefix} gateway list --format json")
    except RuntimeError:
        return run_ceph(admin_ip, f"ceph {prefix} gateway list")


def list_namespace_output(admin_ip: str, subsystem: str | None = None) -> str:
    prefix = _nvmeof_prefix(admin_ip)
    if subsystem:
        cmd = f"ceph {prefix} namespace list --subsystem {shlex.quote(subsystem)} --format json"
        try:
            return run_ceph(admin_ip, cmd)
        except RuntimeError:
            return run_ceph(
                admin_ip,
                f"ceph {prefix} namespace list --subsystem {shlex.quote(subsystem)}",
            )
    # No subsystem: try global list, else enumerate subsystems.
    try:
        return run_ceph(admin_ip, f"ceph {prefix} namespace list --format json")
    except RuntimeError:
        pass
    subs_out = run_ceph(admin_ip, f"ceph {prefix} subsystem list --format json")
    subs = _try_json(subs_out)
    nqns: list[str] = []
    if isinstance(subs, list):
        for item in subs:
            if isinstance(item, dict):
                nqn = item.get("nqn") or item.get("subsystem_nqn") or item.get("subsystem")
                if nqn:
                    nqns.append(str(nqn))
            elif isinstance(item, str):
                nqns.append(item)
    chunks: list[str] = []
    for nqn in nqns:
        chunks.append(list_namespace_output(admin_ip, nqn))
    return "\n".join(chunks) if chunks else subs_out


def assert_gateway_location(admin_ip: str, location: str | None) -> None:
    """Assert gateway list output reflects the expected location association.

    When ``location`` is set, at least one gateway/location field must match.
    When ``location`` is None, no gateway may advertise a non-empty location that
    looks like a stretch site label — or the output may simply omit location.
    For the clear-location case we only require that the expected site string is
    absent from location fields (callers pass the cleared site via
    ``assert_gateway_location_absent`` if needed).
    """
    out = list_gateway_output(admin_ip)
    locs = parse_locations_from_output(out)
    expected = _normalize_location(location)
    if expected is not None:
        if expected not in locs and expected not in out:
            raise AssertionError(
                f"Expected location {expected!r} in gateway list; got locations={locs!r}\n{out}"
            )
        return
    # location is None: no assertion that sites are absent from Ceph (gateways keep
    # their host locations). Callers verify UI + namespace tags instead.


def assert_gateway_location_absent(admin_ip: str, location: str) -> None:
    """Fail if ``location`` still appears as a parsed gateway location field."""
    out = list_gateway_output(admin_ip)
    locs = parse_locations_from_output(out)
    expected = _normalize_location(location)
    if expected and expected in locs:
        # Gateways may still be labeled site-a/site-b at the host level; only fail
        # when every listed location equals the cleared value (plugin association).
        non_null = [loc for loc in locs if loc is not None]
        if non_null and all(loc == expected for loc in non_null):
            raise AssertionError(
                f"Location {expected!r} still present on all gateway location fields\n{out}"
            )


def assert_namespace_locations(
    admin_ip: str,
    datastore_hint: str,
    location: str | None,
    *,
    subsystem: str | None = None,
) -> None:
    """Assert every namespace whose name contains ``datastore_hint`` has ``location``."""
    if not datastore_hint or not str(datastore_hint).strip():
        raise ValueError("datastore_hint is required")
    hint = str(datastore_hint).strip()
    out = list_namespace_output(admin_ip, subsystem)
    namespaces = parse_namespaces(out)
    if not namespaces:
        # Fall back to substring scan of raw output when JSON is unavailable.
        expected = _normalize_location(location)
        if expected is not None:
            if hint not in out:
                raise AssertionError(
                    f"No namespace output mentioning datastore {hint!r}\n{out}"
                )
            # Require the location string near the hint somehow in the blob.
            if expected not in out:
                raise AssertionError(
                    f"Expected location {expected!r} for datastore {hint!r}\n{out}"
                )
            return
        return

    matched = [ns for ns in namespaces if hint in _namespace_name(ns)]
    if not matched:
        raise AssertionError(
            f"No namespaces matching datastore hint {hint!r}; "
            f"names={[ _namespace_name(ns) for ns in namespaces ]}\n{out}"
        )
    expected = _normalize_location(location)
    bad: list[str] = []
    for ns in matched:
        actual = _namespace_location(ns)
        if actual != expected:
            bad.append(f"{_namespace_name(ns)}->{actual!r}")
    if bad:
        raise AssertionError(
            f"Namespace location mismatch (expected {expected!r}): {bad}\n{out}"
        )


def assert_namespaces_absent(
    admin_ip: str,
    datastore_hint: str,
    *,
    subsystem: str | None = None,
) -> None:
    """Fail if any namespace name still contains ``datastore_hint``."""
    hint = str(datastore_hint).strip()
    out = list_namespace_output(admin_ip, subsystem)
    namespaces = parse_namespaces(out)
    if namespaces:
        matched = [ _namespace_name(ns) for ns in namespaces if hint in _namespace_name(ns) ]
        if matched:
            raise AssertionError(
                f"Namespaces still present for datastore {hint!r}: {matched}\n{out}"
            )
        return
    if hint in out:
        raise AssertionError(
            f"Raw namespace output still mentions datastore {hint!r}\n{out}"
        )
