"""
Regression tests for the Silver transform:

1. Personio XML feeds produce Silver rows.
2. Lever and Ashby postings carry the employer name from their board URL.
"""
import pytest

from jobmarket.config.settings import settings
from jobmarket.spark.pipeline import LakehouseETLPipeline
from jobmarket.spark.transform import process_bronze_dataset

PERSONIO_XML = """<?xml version="1.0" encoding="UTF-8"?>
<workzag-jobs>
  <position>
    <id>101</id>
    <subcompany>Acme GmbH</subcompany>
    <office>Berlin</office>
    <name>Senior Python Engineer</name>
    <employmentType>permanent</employmentType>
    <createdAt>2026-11-01T10:00:00+00:00</createdAt>
    <jobDescriptions>
      <jobDescription><name>Tasks</name><value><![CDATA[<p>Build pipelines on AWS.</p>]]></value></jobDescription>
    </jobDescriptions>
  </position>
  <position>
    <id>102</id>
    <name>Office Manager</name>
  </position>
</workzag-jobs>"""


@pytest.mark.parametrize("payload", [
    {"xml_content": PERSONIO_XML},
    PERSONIO_XML,
    {"data": {"xml_content": PERSONIO_XML}},
])
def test_personio_xml_produces_silver_rows(payload, monkeypatch):
    monkeypatch.setattr(settings, "personio_company", "acme")

    result = process_bronze_dataset([payload], source="personio", run_id="r")

    assert result["raw_records_count"] == 2
    assert result["quarantined_records_count"] == 0
    first, second = sorted(result["deduped_postings"], key=lambda r: r["source_job_id"])
    assert first["canonical_job_id"] == "personio:101"
    assert first["job_title"] == "Senior Python Engineer"
    assert first["company_name"] == "Acme GmbH"
    assert first["location"] == "Berlin"
    assert "Build pipelines on AWS." in first["job_description"]
    assert "<p>" not in first["job_description"]
    assert {"Python", "AWS"} <= set(first["required_skills"])
    assert first["posted_at"].year == 2026
    # No <subcompany> in the feed: fall back to the configured Personio company
    assert second["company_name"] == "acme"


def test_malformed_personio_xml_yields_no_rows():
    result = process_bronze_dataset([{"xml_content": "<workzag-jobs><position>"}], source="personio", run_id="r")

    assert result["deduped_postings"] == []


def test_personio_rows_reach_the_silver_table(tmp_path):
    pipeline = LakehouseETLPipeline(local_base_dir=str(tmp_path), aws_profile=None)

    summary = pipeline.run_pipeline(source_data={"personio": [{"xml_content": PERSONIO_XML}]})

    assert summary["unique_silver_records"] == 2


def company_of(source, item):
    result = process_bronze_dataset([[item]], source=source, run_id="r")
    return result["deduped_postings"][0]["company_name"]


@pytest.mark.parametrize("source, item, expected", [
    ("lever", {"id": "1", "text": "Engineer", "hostedUrl": "https://jobs.lever.co/acme/1"}, "acme"),
    ("lever", {"id": "1", "text": "Engineer", "hostedUrl": "https://jobs.eu.lever.co/acme-eu/1"}, "acme-eu"),
    ("ashby", {"id": "1", "title": "Engineer", "jobUrl": "https://jobs.ashbyhq.com/Acme%20Labs/1"}, "Acme Labs"),
])
def test_company_name_comes_from_board_url(source, item, expected):
    assert company_of(source, item) == expected


@pytest.mark.parametrize("source, url_field", [("lever", "hostedUrl"), ("ashby", "jobUrl")])
def test_explicit_company_name_wins_over_url(source, url_field):
    item = {"id": "1", "title": "Engineer", "text": "Engineer", "company_name": "Acme Inc",
            url_field: "https://jobs.lever.co/other/1"}

    assert company_of(source, item) == "Acme Inc"


@pytest.mark.parametrize("source, url_field, placeholder", [
    ("lever", "hostedUrl", "Lever Employer"),
    ("ashby", "jobUrl", "Ashby Employer"),
])
@pytest.mark.parametrize("url", [None, "https://careers.example.com/jobs/1"])
def test_unrecognised_url_keeps_placeholder(source, url_field, placeholder, url):
    item = {"id": "1", "title": "Engineer", "text": "Engineer", url_field: url}

    assert company_of(source, item) == placeholder
