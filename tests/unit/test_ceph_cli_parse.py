"""Unit tests for Ceph NVMe-oF location parsing (no SSH)."""

from __future__ import annotations

import json

import pytest

from src.ceph_cli import (
    assert_namespace_locations,
    assert_namespaces_absent,
    parse_locations_from_output,
    parse_namespaces,
)


GATEWAY_JSON = json.dumps(
    [
        {"id": "gw1", "hostname": "ceph-a", "location": "site-a"},
        {"id": "gw2", "hostname": "ceph-b", "location": "site-b"},
    ]
)

NAMESPACE_JSON = json.dumps(
    [
        {
            "nsid": 1,
            "rbd_image_name": "ds_stretch_site_a",
            "rbd_pool_name": "replica_pool",
            "location": "site-a",
        },
        {
            "nsid": 2,
            "rbd_image_name": "ds_stretch_site_a",
            "rbd_pool_name": "replica_pool",
            "location": "site-a",
        },
        {
            "nsid": 3,
            "rbd_image_name": "other_ds",
            "location": None,
        },
    ]
)


def test_parse_locations_from_gateway_json():
    locs = parse_locations_from_output(GATEWAY_JSON)
    assert locs == ["site-a", "site-b"]


def test_parse_locations_from_text():
    text = "Gateway gw1 location: site-a\nGateway gw2 location: site-b\n"
    assert parse_locations_from_output(text) == ["site-a", "site-b"]


def test_parse_namespaces():
    nss = parse_namespaces(NAMESPACE_JSON)
    assert len(nss) == 3
    assert nss[0]["rbd_image_name"] == "ds_stretch_site_a"


def test_assert_namespace_locations_match(monkeypatch):
    monkeypatch.setattr(
        "src.ceph_cli.list_namespace_output",
        lambda *_a, **_k: NAMESPACE_JSON,
    )
    assert_namespace_locations("172.16.200.51", "ds_stretch_site_a", "site-a")


def test_assert_namespace_locations_mismatch(monkeypatch):
    monkeypatch.setattr(
        "src.ceph_cli.list_namespace_output",
        lambda *_a, **_k: NAMESPACE_JSON,
    )
    with pytest.raises(AssertionError, match="Namespace location mismatch"):
        assert_namespace_locations("172.16.200.51", "ds_stretch_site_a", "site-b")


def test_assert_namespace_locations_none(monkeypatch):
    payload = json.dumps(
        [{"rbd_image_name": "ds_noloc", "location": None}]
    )
    monkeypatch.setattr(
        "src.ceph_cli.list_namespace_output",
        lambda *_a, **_k: payload,
    )
    assert_namespace_locations("172.16.200.51", "ds_noloc", None)


def test_assert_namespaces_absent(monkeypatch):
    monkeypatch.setattr(
        "src.ceph_cli.list_namespace_output",
        lambda *_a, **_k: NAMESPACE_JSON,
    )
    assert_namespaces_absent("172.16.200.51", "gone_ds")
    with pytest.raises(AssertionError, match="still present"):
        assert_namespaces_absent("172.16.200.51", "ds_stretch_site_a")
