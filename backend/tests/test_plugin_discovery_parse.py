"""Unit tests for plugin discovery pool-type parsing (no live Selenium)."""

from app.services.plugin_discovery import (
    extract_replica_pools_from_rows,
    is_replica_pool_type,
)


def test_is_replica_pool_type_accepts_replica_labels():
    assert is_replica_pool_type("Replica")
    assert is_replica_pool_type("replicated")
    assert is_replica_pool_type("REPLICATED")


def test_is_replica_pool_type_rejects_erasure():
    assert not is_replica_pool_type("Erasure")
    assert not is_replica_pool_type("erasure coded")
    assert not is_replica_pool_type("")


def test_extract_replica_pools_skips_erasure():
    rows = [
        ["rbd_replica", "Replica", "Yes", "", ""],
        ["ec_pool", "Erasure", "No", "", ""],
        ["pool_b", "replicated", "Yes", "site-a", "15m"],
    ]
    assert extract_replica_pools_from_rows(rows) == ["rbd_replica", "pool_b"]


def test_extract_replica_pools_handles_short_rows():
    assert extract_replica_pools_from_rows([["only_name"], []]) == []
