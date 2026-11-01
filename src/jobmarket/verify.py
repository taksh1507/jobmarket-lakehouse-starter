"""Public and authenticated job board API verification harness."""
import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional
import httpx

from jobmarket.adapters.registry import registry
from jobmarket.cli import run_verify
from jobmarket.config.providers import PROVIDER_CATALOG
from jobmarket.ingestion.engine import IngestionEngine
from jobmarket.models.verification import VerificationStatus
from jobmarket.storage.local import LocalStorageBackend

# Legacy SOURCES dictionary preserved for backward compatibility
SOURCES = {
    "greenhouse": {
        "url": "https://boards-api.greenhouse.io/v1/boards/{board}/jobs?content=true",
        "sample": "greenhouse",
        "extract": lambda d: d.get("jobs", []),
    },
    "lever": {
        "url": "https://api.lever.co/v0/postings/{board}?mode=json",
        "sample": "leverdemo",
        "extract": lambda d: d if isinstance(d, list) else [],
    },
    "ashby": {
        "url": "https://api.ashbyhq.com/posting-api/job-board/{board}",
        "sample": "Ashby",
        "extract": lambda d: d.get("jobs", []),
    },
    "smartrecruiters": {
        "url": "https://api.smartrecruiters.com/v1/companies/{board}/postings?limit=10",
        "sample": "SmartRecruiters",
        "extract": lambda d: d.get("content", []),
    },
    "himalayas": {
        "url": "https://himalayas.app/jobs/api/search?limit=10",
        "sample": None,
        "extract": lambda d: d.get("jobs", []),
    },
    "remotive": {
        "url": "https://remotive.com/api/remote-jobs?limit=10",
        "sample": None,
        "extract": lambda d: d.get("jobs", []),
    },
    "arbeitnow": {
        "url": "https://www.arbeitnow.com/api/job-board-api",
        "sample": None,
        "extract": lambda d: d.get("data", []),
    },
    "breezy": {
        "url": "https://{board}.breezy.hr/json",
        "sample": "breezy-hr",
        "extract": lambda d: d if isinstance(d, list) else [],
    },
}


async def check(client: httpx.AsyncClient, name: str, definition: Dict[str, Any], board: Optional[str], output: Path) -> Dict[str, Any]:
    """Legacy check function for backward compatibility."""
    adapter = registry.get(name)
    if adapter:
        res = await adapter.verify(client, board_slug=board)
        return res.to_dict()

    result = {"source": name, "status": "unknown", "job_count": None}
    return result


async def run(output: Path, boards: Dict[str, str]):
    """Execute verification using IngestionEngine."""
    storage = LocalStorageBackend(base_dir=output)
    engine = IngestionEngine(storage=storage)
    results = await engine.verify_all(boards=boards, save_raw=True)
    engine.generate_reports(results)

    for row in results:
        cnt = row.job_count if row.job_count is not None else "-"
        http_st = row.http_status if row.http_status is not None else "-"
        print(f"{row.source:16} {row.status.value:20} jobs={cnt:<5} HTTP={http_st}")

    print(f"Report: {output / 'reports' / 'api_verification.json'}")
    print(f"Markdown: {output / 'reports' / 'api_verification.md'}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Verify Job Board APIs")
    parser.add_argument("--output", type=Path, default=Path("."))
    parser.add_argument("--boards", type=Path, help="JSON mapping provider to employer board slug")
    parser.add_argument("--all", action="store_true", help="Verify all sources")
    parser.add_argument("--source", type=str, help="Verify single source")
    args = parser.parse_args()

    boards_data = {}
    if args.boards and args.boards.exists():
        boards_data = json.loads(args.boards.read_text(encoding="utf-8"))

    if args.source:
        asyncio.run(run_verify(
            source=args.source,
            output_dir=args.output,
            boards_path=args.boards
        ))
    else:
        asyncio.run(run(args.output, boards_data))
