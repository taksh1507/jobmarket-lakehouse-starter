"""Regression tests for clean_row_dict with array-valued columns."""
import numpy as np

from api.services.analytics_service import clean_row_dict


def test_multi_element_array_is_converted_to_list():
    cleaned = clean_row_dict({"roles": np.array(["engineer", "analyst"])})
    assert cleaned["roles"] == ["engineer", "analyst"]


def test_nan_and_none_become_none():
    cleaned = clean_row_dict({"a": float("nan"), "b": None})
    assert cleaned == {"a": None, "b": None}


def test_scalars_are_preserved():
    cleaned = clean_row_dict({"n": np.int64(3), "f": np.float64(1.5), "s": "x", "t": True})
    assert cleaned == {"n": 3, "f": 1.5, "s": "x", "t": True}
    assert isinstance(cleaned["n"], int)
