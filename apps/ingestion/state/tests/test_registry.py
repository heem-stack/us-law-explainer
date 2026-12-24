import pytest

from state_ingestion.common.adapter_base import StateAdapter
from state_ingestion.registry import ADAPTERS, get_adapter_class


def test_all_registered_adapters_are_state_adapter_subclasses():
    assert len(ADAPTERS) >= 4
    for abbr, cls in ADAPTERS.items():
        assert issubclass(cls, StateAdapter)
        assert cls.state_abbr == abbr


def test_get_adapter_class_is_case_insensitive():
    assert get_adapter_class("ny") is get_adapter_class("NY")


def test_get_adapter_class_raises_for_unimplemented_state():
    with pytest.raises(KeyError):
        get_adapter_class("ZZ")
