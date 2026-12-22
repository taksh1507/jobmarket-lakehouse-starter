"""Each source's own publication date is kept, so trends are not all dated today."""
import pytest

from jobmarket.spark.transform import transform_single_raw_job


@pytest.mark.parametrize("source,fields", [
    ("greenhouse", {"first_published": "2026-09-18T13:27:51-04:00", "updated_at": "2026-12-15T17:31:45-05:00"}),
    ("lever", {"createdAt": 1789752471000}),
    ("arbeitnow", {"created_at": 1789752471}),
    ("himalayas", {"pubDate": 1789752471}),
    ("remotive", {"publication_date": "2026-09-18T17:27:51"}),
])
def test_publication_date_is_read(source, fields):
    raw = {"id": "1", "guid": "1", "title": "Engineer", "text": "Engineer", "companyName": "Acme", **fields}
    record, _ = transform_single_raw_job(raw, source, "r")
    assert record["posted_at"].strftime("%Y-%m-%d") == "2026-09-18"
