"""Regression coverage for JSON-safe analytical values."""
import json

import numpy as np
import pandas as pd

from api.services.analytics_service import clean_row_dict


def test_company_source_arrays_are_json_safe():
    result = clean_row_dict({"active_sources": np.array(["ashby", "greenhouse"]), "empty": np.array([])})
    assert result == {"active_sources": ["ashby", "greenhouse"], "empty": []}
    json.dumps(result, allow_nan=False)


def test_nested_nonfinite_values_and_booleans_are_preserved_safely():
    result = clean_row_dict({"values": np.array([np.nan, np.inf]), "nested": {"missing": pd.NA, "flag": np.bool_(True)}, "flag": True})
    assert result == {"values": [None, None], "nested": {"missing": None, "flag": True}, "flag": True}
    json.dumps(result, allow_nan=False)


def test_zero_dimensional_arrays_and_percentage_aliases():
    result = clean_row_dict({"value": np.array(3), "pct_of_total": 20.5})
    assert result == {"value": 3, "pct_of_total": 20.5, "percentage": 20.5}
