"""Backward-compatible smoke tests."""
from jobmarket.verify import SOURCES


def test_sources_have_https_urls():
    assert len(SOURCES) >= 7
    assert all(item["url"].startswith("https://") for item in SOURCES.values())


def test_extractors():
    assert SOURCES["greenhouse"]["extract"]({"jobs": [{"id": 1}]}) == [{"id": 1}]
    assert SOURCES["lever"]["extract"]([{"id": "a"}]) == [{"id": "a"}]
    assert SOURCES["arbeitnow"]["extract"]({"data": [{"slug": "x"}]}) == [{"slug": "x"}]
