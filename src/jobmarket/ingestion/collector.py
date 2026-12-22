"""
Shared collection core: board configuration, bounded paginated fetching and
per-attempt outcome records. Used by the orchestrator and the live refresh.
"""
import json
import logging
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx

from jobmarket.monitoring.logger import mask_secrets

logger = logging.getLogger("jobmarket.ingestion.collector")

ROOT = Path(__file__).resolve().parents[3]
BOARDS_FILE = ROOT / "configs" / "live_boards.json"
PUBLIC_FEEDS = ("arbeitnow", "himalayas", "remotive")
DEFAULT_MAX_PAGES = 3
# Slugs are substituted into hostnames and paths, so keep them to safe characters.
_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,99}$")


def load_board_config(path: Optional[Path] = None) -> Dict[str, Any]:
    """
    Read the board file: {"per_board_cap": n, "max_pages": n, "<provider>": {slug: company}}.

    Returns {"boards": {provider: {slug: company}}, "per_board_cap": n, "max_pages": n}.
    A missing default file means no boards; a broken or explicit missing file raises.
    """
    target = Path(path) if path else BOARDS_FILE
    if not target.exists():
        if path:
            raise ValueError(f"Board file not found: {target}")
        return {"boards": {}, "per_board_cap": 40, "max_pages": DEFAULT_MAX_PAGES, "prefer_india": False}
    raw = json.loads(target.read_text(encoding="utf-8"))

    boards: Dict[str, Dict[str, str]] = {}
    for provider, entries in raw.items():
        if not isinstance(entries, dict):
            continue
        for slug, company in entries.items():
            if not _SLUG_RE.match(slug) or not str(company).strip():
                raise ValueError(f"Invalid board entry for {provider}: {slug!r}")
        if entries:
            boards[provider] = {slug: str(company).strip() for slug, company in entries.items()}

    cap = int(raw.get("per_board_cap", 40))
    max_pages = int(raw.get("max_pages", DEFAULT_MAX_PAGES))
    if cap < 1 or max_pages < 1:
        raise ValueError("per_board_cap and max_pages must be at least 1")
    return {"boards": boards, "per_board_cap": cap, "max_pages": max_pages,
            "prefer_india": bool(raw.get("prefer_india"))}


def classify_error(error: Exception) -> Tuple[str, Optional[int], bool]:
    """Map an exception to (attempt status, HTTP status, worth retrying)."""
    if isinstance(error, httpx.TimeoutException):
        return "TIMEOUT", None, True
    if isinstance(error, httpx.HTTPStatusError):
        code = error.response.status_code
        if code in (401, 403):
            return "AUTH_FAILED", code, False
        if code == 429:
            return "RATE_LIMITED", code, True
        return "API_ERROR", code, code >= 500
    if isinstance(error, httpx.RequestError):
        return "NETWORK_ERROR", None, True
    if isinstance(error, (ValueError, KeyError, TypeError, AttributeError)):
        return "SCHEMA_ERROR", None, False
    return "API_ERROR", None, True


def _with_query(url: str, **params: Any) -> str:
    parts = urlsplit(url)
    query = {**dict(parse_qsl(parts.query)), **{k: str(v) for k, v in params.items()}}
    return urlunsplit(parts._replace(query=urlencode(query)))


def next_page_url(source: str, first_url: str, data: Any, page: int, seen: int) -> Optional[str]:
    """URL of page `page + 1` for providers with a documented pager, else None."""
    if not isinstance(data, dict):
        return None
    if source == "arbeitnow":
        link = (data.get("links") or {}).get("next")
        # Never follow a link off the provider's own host.
        same_host = link and urlsplit(link).scheme == "https" and urlsplit(link).netloc == urlsplit(first_url).netloc
        return link if same_host else None
    if source == "himalayas" and seen < int(data.get("totalCount") or 0):
        return _with_query(first_url, page=page + 1)
    if source == "smartrecruiters" and seen < int(data.get("totalFound") or 0):
        return _with_query(first_url, offset=seen)
    return None


async def fetch_board(
    adapter,
    client: httpx.AsyncClient,
    board: Optional[str] = None,
    limit: Optional[int] = None,
    max_pages: int = DEFAULT_MAX_PAGES,
    prefer: Optional[Callable[[Dict[str, Any]], bool]] = None,
):
    """
    Fetch one feed or company board, never returning more than `limit` jobs.

    Returns (jobs, attempt, first_page_payload). Failures are reported in
    `attempt` instead of raised so one board cannot stop the others.
    """
    started = time.monotonic()
    attempt: Dict[str, Any] = {
        "source": adapter.name, "board": board, "status": "API_ERROR", "http_status": None,
        "fetched": 0, "accepted": 0, "pages": 0, "truncated": False, "retryable": False,
        "error": None, "attempted_at": datetime.now(timezone.utc).isoformat(),
    }
    jobs: List[Dict[str, Any]] = []
    raw = None
    try:
        if board and not _SLUG_RE.match(board):
            raise ValueError("Board slug contains characters that are unsafe in a URL")
        raw = await adapter.fetch_raw(client, board_slug=board)
        data = raw.data
        attempt.update(http_status=raw.http_status, pages=1)
        jobs = adapter.parse_jobs(data)
        if not isinstance(jobs, list):
            raise ValueError("Response did not contain a job list")

        url = raw.request_url
        while attempt["pages"] < max_pages and (limit is None or len(jobs) < limit):
            url_next = next_page_url(adapter.name, raw.request_url, data, attempt["pages"], len(jobs))
            if not url_next or url_next == url:
                break
            url = url_next
            response = await client.get(url, headers=adapter.get_headers())
            response.raise_for_status()
            data = response.json()
            page_jobs = adapter.parse_jobs(data)
            if not page_jobs:
                break
            jobs = jobs + page_jobs
            attempt["pages"] += 1

        attempt["status"] = "FETCHED" if jobs else "EMPTY"
    except Exception as error:
        status, code, retryable = classify_error(error)
        attempt.update(status="PARTIAL" if jobs else status, retryable=retryable,
                       http_status=code or attempt["http_status"],
                       error=mask_secrets(f"{type(error).__name__}: {error}")[:300])
        logger.warning("[%s%s] %s: %s", adapter.name, f":{board}" if board else "",
                       attempt["status"], attempt["error"])

    attempt["fetched"] = len(jobs)
    if prefer:
        # Stable: preferred jobs move ahead so a cap cuts the others first
        jobs = sorted(jobs, key=lambda job: not prefer(job))
    if limit is not None and len(jobs) > limit:
        jobs = jobs[:max(limit, 0)]
        attempt["truncated"] = True
    attempt["accepted"] = len(jobs)
    attempt["duration_seconds"] = round(time.monotonic() - started, 3)
    return jobs, attempt, raw


def bounded_payload(data: Any, jobs: List[Dict[str, Any]]) -> Any:
    """Keep the provider's response shape but replace its job list with `jobs`."""
    if isinstance(data, list):
        return jobs
    if isinstance(data, dict):
        for key in ("jobs", "data", "content"):
            if isinstance(data.get(key), list):
                return {**data, key: jobs}
    return {"jobs": jobs}
