"""Normalization utilities for raw job posting records."""
import html
import re
import unicodedata
from datetime import datetime, timezone
from typing import Optional, Tuple, Any
from jobmarket.models.job import EmploymentType, WorkplaceType, ExperienceLevel


_HTML_TAG_RE = re.compile(r"<[^>]+>")
_SCRIPT_STYLE_RE = re.compile(r"<(script|style)\b.*?</\1\s*>", re.IGNORECASE | re.DOTALL)
_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_SPACING_RE = re.compile(r"\s+([.,;:!?])")


def clean_html_text(text: Optional[str]) -> Optional[str]:
    """Strip HTML tags and unescape HTML entities, collapsing excessive whitespace."""
    if not text:
        return None
    unescaped = html.unescape(text)
    stripped = _HTML_TAG_RE.sub(" ", _SCRIPT_STYLE_RE.sub(" ", unescaped))
    # Some providers double-escape; also fold full-width and compatibility characters
    stripped = unicodedata.normalize("NFKC", html.unescape(stripped))
    cleaned = _WHITESPACE_RE.sub(" ", stripped).strip()
    cleaned = _PUNCT_SPACING_RE.sub(r"\1", cleaned)
    return cleaned if cleaned else None


def normalize_workplace_type(
    text: Optional[str],
    is_remote: Optional[bool] = None
) -> Tuple[str, bool]:
    """
    Map raw workplace string to WorkplaceType enum value.
    Returns (normalized_type, is_inferred).
    """
    if is_remote is True:
        return WorkplaceType.REMOTE.value, False

    if not text:
        return WorkplaceType.UNSPECIFIED.value, True

    lower = text.lower()
    if "remote" in lower or "anywhere" in lower or "telecommute" in lower or "wfh" in lower:
        return WorkplaceType.REMOTE.value, False
    if "hybrid" in lower or "flexible" in lower:
        return WorkplaceType.HYBRID.value, False
    if "on-site" in lower or "onsite" in lower or "in-office" in lower or "office" in lower:
        return WorkplaceType.ON_SITE.value, False

    return WorkplaceType.UNSPECIFIED.value, True


def normalize_employment_type(text: Optional[str]) -> Tuple[Optional[str], bool]:
    """
    Map raw employment type string to EmploymentType enum value.
    Returns (normalized_type, is_inferred).
    """
    if not text:
        return None, False

    lower = text.lower().replace("-", " ").replace("_", " ")
    if "full time" in lower or "permanent" in lower or "ft" in lower:
        return EmploymentType.FULL_TIME.value, False
    if "part time" in lower or "pt" in lower:
        return EmploymentType.PART_TIME.value, False
    if "contract" in lower or "freelance" in lower or "temporary" in lower or "temp" in lower:
        return EmploymentType.CONTRACT.value, False
    if "intern" in lower or "trainee" in lower:
        return EmploymentType.INTERNSHIP.value, False

    return EmploymentType.OTHER.value, True


def infer_experience_level(job_title: str, text: Optional[str] = None) -> Tuple[Optional[str], bool]:
    """
    Infer experience seniority level from job title and content.
    Returns (level, is_inferred).
    """
    full_text = f"{job_title} {text or ''}".lower()
    if re.search(r"\b(chief|vp|vice president|head of|director)\b", full_text):
        return ExperienceLevel.EXECUTIVE.value, True
    if re.search(r"\b(staff|principal|lead|architect|manager)\b", full_text):
        return ExperienceLevel.LEAD.value, True
    if re.search(r"\b(senior|sr\.?|iii|iv)\b", full_text):
        return ExperienceLevel.SENIOR.value, True
    if re.search(r"\b(entry|junior|jr\.?|associate|intern)\b", full_text):
        return ExperienceLevel.ENTRY.value, True
    if re.search(r"\b(mid|intermediate|ii)\b", full_text):
        return ExperienceLevel.MID.value, True
    return None, False


def parse_iso_datetime(value: Any) -> Optional[datetime]:
    """Robustly parse timestamp strings, ISO strings, or epoch numbers to UTC datetime."""
    if not value:
        return None
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    # If epoch timestamp in milliseconds or seconds
    if isinstance(value, (int, float)):
        # If timestamp is likely milliseconds (> 1e11)
        if value > 1e11:
            return datetime.fromtimestamp(value / 1000.0, tz=timezone.utc)
        return datetime.fromtimestamp(value, tz=timezone.utc)

    if isinstance(value, str):
        # Trim and normalize
        val_str = value.strip()
        try:
            # Try ISO format directly
            dt = datetime.fromisoformat(val_str.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except Exception:
            pass

        # Try common web date formats
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d",
            "%a, %d %b %Y %H:%M:%S %z",
            "%a, %d %b %Y %H:%M:%S GMT",
            "%d/%m/%Y",
            "%m/%d/%Y",
        ):
            try:
                dt = datetime.strptime(val_str, fmt)
                if dt.tzinfo is None:
                    return dt.replace(tzinfo=timezone.utc)
                return dt.astimezone(timezone.utc)
            except Exception:
                continue

    return None
