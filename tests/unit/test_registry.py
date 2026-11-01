"""Unit tests for AdapterRegistry and provider coverage."""
from jobmarket.adapters.registry import registry
from jobmarket.config.providers import PROVIDER_CATALOG, AuthType

EXPECTED_SOURCES = [
    "greenhouse",
    "lever",
    "ashby",
    "smartrecruiters",
    "workable",
    "recruitee",
    "personio",
    "workday",
    "breezy",
    "teamtailor",
    "rippling",
    "bamboohr",
    "adzuna",
    "jooble",
    "himalayas",
    "remotive",
    "arbeitnow",
    "usajobs",
]


def test_all_18_providers_in_catalog():
    assert len(PROVIDER_CATALOG) == 18
    for src in EXPECTED_SOURCES:
        assert src in PROVIDER_CATALOG
        meta = PROVIDER_CATALOG[src]
        assert meta.name == src
        assert meta.documentation_url.startswith("http")
        assert meta.endpoint_template.startswith("http")


def test_all_18_providers_in_registry():
    assert len(registry) == 18
    names = registry.list_names()
    for src in EXPECTED_SOURCES:
        assert src in names
        adapter = registry.get(src)
        assert adapter is not None
        assert adapter.name == src


def test_case_insensitive_lookup():
    assert registry.get("GreenHouse") is not None
    assert registry.get("LEVER") is not None
    assert registry.get("unknown_source") is None


def test_auth_types():
    assert registry.get("greenhouse").meta.auth_type == AuthType.NONE
    assert registry.get("teamtailor").meta.auth_type == AuthType.CUSTOM_HEADER
    assert registry.get("adzuna").meta.auth_type == AuthType.API_KEY
    assert registry.get("bamboohr").meta.auth_type == AuthType.BASIC
    assert registry.get("workable").meta.auth_type == AuthType.BEARER

