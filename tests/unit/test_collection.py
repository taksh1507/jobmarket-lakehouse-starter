"""Multi-board collection, record limits, pagination and failure isolation."""
import json

import httpx
import pytest

from jobmarket.adapters.registry import registry
from jobmarket.ingestion.collector import fetch_board, load_board_config
from jobmarket.ingestion.engine import IngestionEngine
from jobmarket.orchestration.models import PipelineRunConfig
from jobmarket.orchestration.pipeline_orchestrator import PipelineOrchestrator
from jobmarket.storage.local import LocalStorageBackend

_REAL_CLIENT = httpx.AsyncClient


def jobs(prefix, count):
    return [{"id": f"{prefix}{i}", "title": "Python Engineer", "content": "Build data pipelines with Python and SQL.",
             "location": {"name": "Pune"}, "absolute_url": f"https://example.test/{prefix}{i}"} for i in range(count)]


def use_transport(monkeypatch, handler):
    monkeypatch.setattr(
        httpx, "AsyncClient",
        lambda *a, **k: _REAL_CLIENT(*a, **{**k, "transport": httpx.MockTransport(handler)}))


def greenhouse(request):
    slug = request.url.path.split("/")[3]
    if slug == "broken":
        return httpx.Response(500)
    return httpx.Response(200, json={"jobs": jobs(slug, 30)})


def test_repository_board_file_has_the_configured_boards():
    config = load_board_config()
    assert len(config["boards"]["greenhouse"]) == 33
    assert len(config["boards"]["lever"]) == 12
    assert config["prefer_india"]


def test_unsafe_board_slug_is_rejected(tmp_path):
    path = tmp_path / "boards.json"
    path.write_text(json.dumps({"breezy": {"evil.example.com/x?": "Evil"}}))
    with pytest.raises(ValueError):
        load_board_config(path)


@pytest.mark.asyncio
async def test_slug_that_could_change_the_host_is_never_requested():
    def handler(request):
        raise AssertionError(f"unexpected request to {request.url}")

    async with _REAL_CLIENT(transport=httpx.MockTransport(handler)) as client:
        items, attempt, _ = await fetch_board(registry.get("workday"), client, board="attacker.example/x#")
    assert not items and attempt["status"] == "SCHEMA_ERROR"


@pytest.mark.asyncio
async def test_boards_are_capped_named_and_isolated(monkeypatch, tmp_path):
    use_transport(monkeypatch, greenhouse)
    engine = IngestionEngine(storage=LocalStorageBackend(base_dir=tmp_path))
    result = await engine.ingest_source(
        registry.get("greenhouse"), boards={"alpha": "Alpha Inc", "broken": "Broken", "beta": "Beta Inc"},
        per_board_limit=4, max_records=7)

    assert result.status == "PARTIAL"
    assert result.record_count == 7
    assert [a["status"] for a in result.attempts] == ["FETCHED", "API_ERROR", "FETCHED"]
    assert [a["accepted"] for a in result.attempts] == [4, 0, 3]
    with open(result.bronze_location, encoding="utf-8") as stored:
        saved = json.load(stored)["jobs"]
    assert [j["company_name"] for j in saved] == ["Alpha Inc"] * 4 + ["Beta Inc"] * 3


@pytest.mark.asyncio
@pytest.mark.parametrize("source,key", [("remotive", "jobs"), ("himalayas", "jobs"), ("arbeitnow", "data")])
async def test_limit_applies_to_bronze_for_every_payload_shape(monkeypatch, tmp_path, source, key):
    items = [{"id": i, "guid": str(i), "slug": str(i), "title": "Python Engineer"} for i in range(50)]
    use_transport(monkeypatch, lambda request: httpx.Response(200, json={key: items}))
    engine = IngestionEngine(storage=LocalStorageBackend(base_dir=tmp_path))
    result = await engine.ingest_source(registry.get(source), max_records=10)

    assert result.record_count == 10
    with open(result.bronze_location, encoding="utf-8") as stored:
        assert len(json.load(stored)[key]) == 10


@pytest.mark.asyncio
async def test_pagination_follows_pages_until_the_limit(monkeypatch):
    seen = []

    def handler(request):
        page = int(request.url.params.get("page", 1))
        seen.append(page)
        return httpx.Response(200, json={
            "data": [{"slug": f"{page}-{i}"} for i in range(5)],
            "links": {"next": f"https://www.arbeitnow.com/api/job-board-api?page={page + 1}"}})

    async with _REAL_CLIENT(transport=httpx.MockTransport(handler)) as client:
        items, attempt, _ = await fetch_board(registry.get("arbeitnow"), client, limit=12, max_pages=10)

    assert seen == [1, 2, 3]
    assert len(items) == 12 and attempt["truncated"]


@pytest.mark.asyncio
async def test_pagination_never_leaves_the_provider_host():
    def handler(request):
        assert request.url.host == "www.arbeitnow.com"
        return httpx.Response(200, json={"data": [{"slug": "a"}],
                                         "links": {"next": "https://attacker.example/x"}})

    async with _REAL_CLIENT(transport=httpx.MockTransport(handler)) as client:
        _, attempt, _ = await fetch_board(registry.get("arbeitnow"), client)
    assert attempt["pages"] == 1


@pytest.mark.asyncio
async def test_failed_later_page_is_partial_not_complete():
    def handler(request):
        if request.url.params.get("page"):
            return httpx.Response(429)
        return httpx.Response(200, json={"jobs": [{"guid": "a"}], "totalCount": 100})

    async with _REAL_CLIENT(transport=httpx.MockTransport(handler)) as client:
        items, attempt, _ = await fetch_board(registry.get("himalayas"), client)
    assert len(items) == 1 and attempt["status"] == "PARTIAL" and attempt["retryable"]


@pytest.mark.asyncio
async def test_orchestrator_collects_configured_boards_under_a_run_limit(monkeypatch, tmp_path):
    use_transport(monkeypatch, greenhouse)
    board_file = tmp_path / "boards.json"
    board_file.write_text(json.dumps({"per_board_cap": 5, "greenhouse": {"alpha": "Alpha", "beta": "Beta"}}))
    config = PipelineRunConfig(run_id="boards_run", sources=["greenhouse"], boards_path=str(board_file),
                               max_total_records=8)
    orchestrator = PipelineOrchestrator(config=config, checkpoint_dir=str(tmp_path / "cp"),
                                        reports_dir=str(tmp_path / "rep"), base_dir=str(tmp_path / "data"))
    report = await orchestrator.execute()

    assert report.status == "SUCCESS", report.error
    assert report.metrics.raw_records_count == 8
    assert report.metrics.valid_silver_records == 8
    log = (tmp_path / "rep" / "collection_attempts.jsonl").read_text().splitlines()
    assert [json.loads(line)["board"] for line in log] == ["alpha", "beta"]
