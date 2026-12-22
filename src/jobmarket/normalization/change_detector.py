"""
Deterministic Change Data Capture (CDC), Content Fingerprinting and Job Lifecycle Management.
"""
import hashlib
import json
import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple

logger = logging.getLogger(__name__)


class JobLifecycleStatus(str, Enum):
    """Lifecycle statuses for job postings."""
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"
    UNKNOWN = "UNKNOWN"


class ChangeClassification(str, Enum):
    """Change classification categories for incremental ingestion."""
    INSERTED = "INSERTED"
    UPDATED = "UPDATED"
    UNCHANGED = "UNCHANGED"
    REJECTED = "REJECTED"
    CLOSED = "CLOSED"
    REOPENED = "REOPENED"


def compute_deterministic_content_hash(record: Dict[str, Any]) -> str:
    """
    Generate a deterministic SHA-256 content hash representing semantic record state.
    
    Invariants:
    1. Volatile fields (collected_at, run_id, ingestion_timestamp, first_seen_at, last_seen_at)
       are strictly excluded to avoid false updates.
    2. Field ordering is agnostic (keys are sorted canonically).
    3. Nulls, empty strings, and case differences are normalized consistently.
    4. Skills are sorted, lowercased, and deduplicated.
    """
    # Extract and normalize semantic attributes
    title = (record.get("job_title") or "").strip().lower()
    company = (record.get("company_name") or "").strip().lower()
    description = (record.get("job_description") or "").strip()
    location = (record.get("location") or "").strip().lower()
    country = (record.get("country") or "").strip().upper()
    employment_type = (record.get("employment_type") or "").strip().upper()
    workplace_type = (record.get("workplace_type") or "").strip().upper()
    seniority = (record.get("seniority") or record.get("experience_level") or "").strip().upper()
    
    # Salary fields (round numeric values to 2 decimals to avoid float jitter)
    sal_min = record.get("salary_min_annualized") or record.get("salary_min")
    sal_max = record.get("salary_max_annualized") or record.get("salary_max")
    sal_min_norm = round(float(sal_min), 2) if sal_min is not None else None
    sal_max_norm = round(float(sal_max), 2) if sal_max is not None else None
    currency = (record.get("salary_currency") or "").strip().upper()
    
    posting_status = (record.get("posting_status") or "ACTIVE").strip().upper()
    
    def normalized_list(*keys: str) -> List[str]:
        for key in keys:
            values = record.get(key)
            if values is not None and len(values):
                return sorted({str(v).strip().lower() for v in values if str(v).strip()})
        return []

    # Canonical payload for hashing. Only CLOSED is a material status change:
    # providers report open jobs as ACTIVE, RECENTLY_OBSERVED or nothing.
    hash_payload = {
        "title": title,
        "company": company,
        "description": " ".join(description.split()),
        "location": location,
        "country": country,
        "employment_type": employment_type,
        "workplace_type": workplace_type,
        "seniority": seniority,
        "salary_min": sal_min_norm,
        "salary_max": sal_max_norm,
        "salary_currency": currency,
        "salary_period": str(record.get("salary_period") or "").strip().lower(),
        "closed": posting_status == "CLOSED",
        "skills": normalized_list("required_skills", "skills"),
        "preferred_skills": normalized_list("preferred_skills"),
        "application_url": str(record.get("application_url") or record.get("job_url") or "").strip(),
        "closing_date": str(record.get("closing_date") or "")[:10],
    }

    serialized = json.dumps(hash_payload, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(serialized.encode("utf-8")).hexdigest()


class ChangeDetector:
    """
    Evaluates and classifies incoming records against existing Silver Iceberg state.
    """

    def __init__(self):
        pass

    @staticmethod
    def classify_and_reconcile_record(
        incoming: Dict[str, Any],
        existing: Optional[Dict[str, Any]],
        current_time: Optional[datetime] = None
    ) -> Tuple[ChangeClassification, Dict[str, Any]]:
        """
        Classifies incoming record against existing record, managing lifecycle timestamps.
        
        Returns:
            Tuple of (ChangeClassification, reconciled_record_dict)
        """
        now = current_time or datetime.now(timezone.utc)
        reconciled = dict(incoming)

        # 1. New Record (INSERT)
        if existing is None:
            reconciled["first_seen_at"] = incoming.get("first_seen_at") or now
            reconciled["last_seen_at"] = now
            reconciled["posting_status"] = incoming.get("posting_status") or JobLifecycleStatus.ACTIVE.value
            if not reconciled.get("content_hash"):
                reconciled["content_hash"] = compute_deterministic_content_hash(reconciled)
            return ChangeClassification.INSERTED, reconciled

        # Existing record present: preserve canonical ID and first_seen_at
        cid = existing.get("canonical_job_id")
        reconciled["canonical_job_id"] = cid
        reconciled["first_seen_at"] = existing.get("first_seen_at") or now
        reconciled["last_seen_at"] = now

        existing_status = existing.get("posting_status") or JobLifecycleStatus.ACTIVE.value
        incoming_status = incoming.get("posting_status") or JobLifecycleStatus.ACTIVE.value

        # Compare both sides with the same function; stored hashes may predate it
        incoming_hash = compute_deterministic_content_hash(incoming)
        existing_hash = compute_deterministic_content_hash(existing)
        reconciled["content_hash"] = incoming_hash

        # 2. Check for explicit closure indication from provider
        # (Only authoritative provider signals, not absence from batch)
        if incoming_status == JobLifecycleStatus.CLOSED.value and existing_status != JobLifecycleStatus.CLOSED.value:
            reconciled["posting_status"] = JobLifecycleStatus.CLOSED.value
            reconciled["closed_at"] = now
            merged = {**existing, **reconciled}
            return ChangeClassification.CLOSED, merged

        # 3. Check for Reopening
        if existing_status == JobLifecycleStatus.CLOSED.value and incoming_status != JobLifecycleStatus.CLOSED.value:
            reconciled["posting_status"] = JobLifecycleStatus.REOPENED.value
            reconciled["reopened_at"] = now
            merged = {**existing, **reconciled}
            return ChangeClassification.REOPENED, merged

        # 4. Check for Content Modification
        if incoming_hash != existing_hash:
            # Check timestamps to prevent regression from out-of-order batches
            in_ts = incoming.get("collected_at") or incoming.get("posted_at") or now
            ex_ts = existing.get("collected_at") or existing.get("posted_at") or datetime.min.replace(tzinfo=timezone.utc)

            # Safely parse strings to datetime if necessary
            if isinstance(in_ts, str):
                try:
                    in_ts = datetime.fromisoformat(in_ts.replace("Z", "+00:00"))
                except Exception:
                    in_ts = now
            if isinstance(ex_ts, str):
                try:
                    ex_ts = datetime.fromisoformat(ex_ts.replace("Z", "+00:00"))
                except Exception:
                    ex_ts = datetime.min.replace(tzinfo=timezone.utc)

            # Ensure timezone awareness
            if isinstance(in_ts, datetime) and in_ts.tzinfo is None:
                in_ts = in_ts.replace(tzinfo=timezone.utc)
            if isinstance(ex_ts, datetime) and ex_ts.tzinfo is None:
                ex_ts = ex_ts.replace(tzinfo=timezone.utc)

            if in_ts >= ex_ts:
                # Valid newer update: overlay fields while preserving historical provenance
                merged = {**existing, **reconciled}
                merged["posting_status"] = existing_status if existing_status in [JobLifecycleStatus.REOPENED.value] else incoming_status
                return ChangeClassification.UPDATED, merged
            else:
                # Incoming is older than existing; retain existing
                existing_reconciled = dict(existing)
                existing_reconciled["last_seen_at"] = now
                return ChangeClassification.UNCHANGED, existing_reconciled

        # 5. Content Unchanged
        existing_reconciled = dict(existing)
        existing_reconciled["last_seen_at"] = now
        return ChangeClassification.UNCHANGED, existing_reconciled

    @staticmethod
    def reconcile_batch(
        incoming_postings: List[Dict[str, Any]],
        existing_postings: List[Dict[str, Any]],
        current_time: Optional[datetime] = None
    ) -> Dict[str, Any]:
        """
        Reconciles an entire batch of incoming postings against historical Silver Iceberg records.
        
        Returns:
            Dict containing:
                - reconciled_postings: List[Dict[str, Any]] (All active & historical records)
                - classification_counts: Dict[str, int] (counts of INSERTED, UPDATED, UNCHANGED, etc.)
                - changed_job_ids: Set[str] (canonical_job_ids that were inserted, updated, closed, or reopened)
        """
        now = current_time or datetime.now(timezone.utc)
        existing_map: Dict[str, Dict[str, Any]] = {
            p["canonical_job_id"]: p for p in existing_postings if p.get("canonical_job_id")
        }

        classification_counts = {
            ChangeClassification.INSERTED.value: 0,
            ChangeClassification.UPDATED.value: 0,
            ChangeClassification.UNCHANGED.value: 0,
            ChangeClassification.CLOSED.value: 0,
            ChangeClassification.REOPENED.value: 0,
            ChangeClassification.REJECTED.value: 0,
        }
        changed_job_ids: Set[str] = set()

        for inc in incoming_postings:
            cid = inc.get("canonical_job_id")
            if not cid:
                classification_counts[ChangeClassification.REJECTED.value] += 1
                continue

            existing = existing_map.get(cid)
            classification, reconciled_rec = ChangeDetector.classify_and_reconcile_record(
                incoming=inc,
                existing=existing,
                current_time=now
            )
            classification_counts[classification.value] += 1

            if classification in [
                ChangeClassification.INSERTED,
                ChangeClassification.UPDATED,
                ChangeClassification.CLOSED,
                ChangeClassification.REOPENED
            ]:
                changed_job_ids.add(cid)

            # Update map with latest reconciled record
            existing_map[cid] = reconciled_rec

        return {
            "reconciled_postings": list(existing_map.values()),
            "classification_counts": classification_counts,
            "changed_job_ids": changed_job_ids,
        }

