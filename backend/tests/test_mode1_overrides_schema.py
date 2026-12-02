"""Unit tests for Mode 1 selected_tests.overrides validation."""

import pytest

from app.schemas.test_run import TestRunCreate, parse_case_config_overrides


def test_schema_documents_overrides_shape():
    field = TestRunCreate.model_fields["selected_tests"]
    assert "overrides" in (field.description or "")


def test_parse_overrides_happy_path():
    known = {"t1", "t2"}
    result = parse_case_config_overrides(
        {"test_ids": ["t1"], "overrides": {"t1": {"datastore_name": "ds1"}}},
        known,
    )
    assert result == {"t1": {"datastore_name": "ds1"}}


def test_parse_overrides_empty_when_missing():
    assert parse_case_config_overrides({"test_ids": ["t1"]}, {"t1"}) == {}
    assert parse_case_config_overrides(None, {"t1"}) == {}


def test_parse_overrides_rejects_unknown_test_id():
    with pytest.raises(ValueError, match="unknown test IDs"):
        parse_case_config_overrides(
            {"overrides": {"missing": {"a": 1}}},
            {"t1"},
        )


def test_parse_overrides_rejects_non_dict_value():
    with pytest.raises(ValueError, match="must be a dict"):
        parse_case_config_overrides(
            {"overrides": {"t1": "not-a-dict"}},
            {"t1"},
        )


def test_parse_overrides_rejects_non_dict_overrides_container():
    with pytest.raises(ValueError, match="overrides must be a dict"):
        parse_case_config_overrides({"overrides": ["bad"]}, {"t1"})
