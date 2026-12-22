"""
monitoring/collectors/local_gold.py

Collector for inspecting Lakehouse Gold generation manifests, dataset presence,
schema consistency, non-negative record invariants, and data freshness.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from typing import Any, Dict, List, Optional
import pyarrow.parquet as pq

from monitoring.config import (
    EXPECTED_GOLD_MARTS,
    GOLD_GENERATION_CRITICAL_HOURS,
    GOLD_GENERATION_WARNING_HOURS,
    LOCAL_CACHE_DIR,
    LOCAL_GOLD_DIR,
)
from monitoring.models import MonitoringObservation
from monitoring.severity import CheckStatus, SeverityLevel


class GoldCollector:
    """Collects and evaluates observations from Gold generation manifests and Parquet files."""

    def __init__(self, gold_dir: Optional[Path] = None, cache_dir: Optional[Path] = None):
        self.gold_dir = gold_dir or LOCAL_GOLD_DIR
        self.cache_dir = cache_dir or LOCAL_CACHE_DIR

    def collect(self, environment: str = "local") -> List[MonitoringObservation]:
        observations: List[MonitoringObservation] = []
        t0 = time.perf_counter()

        # 1. Locate Active Generation Manifest
        manifest_path: Optional[Path] = None
        current_json_path = self.cache_dir / "current.json"
        generation_id: Optional[str] = None
        manifest_data: Optional[Dict[str, Any]] = None

        if current_json_path.exists():
            try:
                with open(current_json_path, "r", encoding="utf-8") as f:
                    curr_info = json.load(f)
                generation_id = curr_info.get("current_generation_id")
                gen_path_str = curr_info.get("generation_path")
                if gen_path_str:
                    # S3 sync and the live refresh name the manifest differently
                    for name in ("generation_manifest.json", "latest_generation.json"):
                        candidate = Path(gen_path_str) / name
                        if candidate.exists():
                            manifest_path = candidate
                            break
            except Exception as e:
                observations.append(
                    MonitoringObservation(
                        check_id="check_gold_current_json_readable",
                        check_name="Gold Current Cache Pointer Readable",
                        component="gold",
                        environment=environment,
                        status=CheckStatus.WARNING,
                        severity=SeverityLevel.MEDIUM,
                        message=f"Failed to parse local current.json pointer: {e}",
                        evidence={"error": str(e), "path": str(current_json_path)},
                        recommended_action="Inspect local .cache/jobmarket/current.json or resync from S3.",
                    )
                )

        if not manifest_path and self.gold_dir.exists():
            # Check local data/gold directly
            candidate = self.gold_dir / "latest_generation.json"
            if candidate.exists():
                manifest_path = candidate

        # Observation 1: Manifest Exists
        if not manifest_path or not manifest_path.exists():
            duration_ms = round((time.perf_counter() - t0) * 1000, 2)
            observations.append(
                MonitoringObservation(
                    check_id="check_gold_manifest_exists",
                    check_name="Gold Generation Manifest Exists",
                    component="gold",
                    environment=environment,
                    status=CheckStatus.CRITICAL,
                    severity=SeverityLevel.CRITICAL,
                    message="No validated Lakehouse Gold generation manifest found locally.",
                    evidence={"searched_paths": [str(self.cache_dir), str(self.gold_dir)]},
                    duration_ms=duration_ms,
                    recommended_action="Execute 'python scripts/sync_dashboard_gold.py' or run local pipeline orchestrator to generate Gold marts.",
                )
            )
            return observations

        # Load Manifest JSON
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest_data = json.load(f)
        except Exception as e:
            observations.append(
                MonitoringObservation(
                    check_id="check_gold_manifest_valid_json",
                    check_name="Gold Manifest Valid JSON",
                    component="gold",
                    environment=environment,
                    status=CheckStatus.CRITICAL,
                    severity=SeverityLevel.CRITICAL,
                    message=f"Gold generation manifest at {manifest_path} is corrupt or unreadable: {e}",
                    evidence={"path": str(manifest_path), "error": str(e)},
                    recommended_action="Re-generate Gold datasets or restore generation_manifest.json from backup.",
                )
            )
            return observations

        gen_id = manifest_data.get("generation_id", generation_id or "unknown")
        status_val = manifest_data.get("status", "UNKNOWN")
        datasets_dict = manifest_data.get("datasets", {})

        # Observation 2: Generation Status Committed
        if status_val == "COMMITTED":
            observations.append(
                MonitoringObservation(
                    check_id="check_gold_manifest_committed",
                    check_name="Gold Generation Committed Status",
                    component="gold",
                    environment=environment,
                    status=CheckStatus.HEALTHY,
                    severity=SeverityLevel.INFO,
                    message=f"Gold generation '{gen_id}' is marked COMMITTED.",
                    evidence={"generation_id": gen_id, "status": status_val, "manifest_path": str(manifest_path)},
                    generation_id=gen_id,
                )
            )
        else:
            observations.append(
                MonitoringObservation(
                    check_id="check_gold_manifest_committed",
                    check_name="Gold Generation Committed Status",
                    component="gold",
                    environment=environment,
                    status=CheckStatus.CRITICAL,
                    severity=SeverityLevel.HIGH,
                    message=f"Gold generation '{gen_id}' has unexpected status: '{status_val}'. Expected COMMITTED.",
                    evidence={"generation_id": gen_id, "status": status_val},
                    generation_id=gen_id,
                    recommended_action="Investigate whether Gold compilation failed mid-execution. Rerun Gold publication.",
                )
            )

        # Observation 3: 10 Expected Marts Presence
        gen_dir = manifest_path.parent
        missing_marts: List[str] = []
        corrupt_marts: List[str] = []
        non_negative_violations: List[str] = []

        for mart_name in EXPECTED_GOLD_MARTS:
            p_file = gen_dir / f"{mart_name}.parquet"
            if not p_file.exists():
                # Check fallback in gold_dir
                fallback = self.gold_dir / f"{mart_name}.parquet"
                if fallback.exists():
                    p_file = fallback
                else:
                    missing_marts.append(mart_name)
                    continue

            # Check readable and non-negative
            try:
                table = pq.read_table(p_file)
                # Verify numeric columns non-negative
                for col_name in table.column_names:
                    if col_name in ["total_postings", "job_count", "demand_count", "sample_size"]:
                        col_vals = table.column(col_name).to_pylist()
                        if any(v is not None and v < 0 for v in col_vals):
                            non_negative_violations.append(f"{mart_name}.{col_name}")
            except Exception:
                corrupt_marts.append(mart_name)

        if not missing_marts and not corrupt_marts:
            observations.append(
                MonitoringObservation(
                    check_id="check_gold_marts_presence",
                    check_name="All 10 Gold Marts Present & Valid",
                    component="gold",
                    environment=environment,
                    status=CheckStatus.HEALTHY,
                    severity=SeverityLevel.INFO,
                    message="All 10 required Gold analytical datasets are present and valid Parquet.",
                    evidence={"expected_count": len(EXPECTED_GOLD_MARTS), "present_count": 10},
                    generation_id=gen_id,
                )
            )
        else:
            observations.append(
                MonitoringObservation(
                    check_id="check_gold_marts_presence",
                    check_name="All 10 Gold Marts Present & Valid",
                    component="gold",
                    environment=environment,
                    status=CheckStatus.CRITICAL,
                    severity=SeverityLevel.CRITICAL,
                    message=f"Gold mart integrity failure: missing={missing_marts}, corrupt={corrupt_marts}",
                    evidence={"missing": missing_marts, "corrupt": corrupt_marts},
                    generation_id=gen_id,
                    recommended_action="Execute pipeline orchestrator or sync_dashboard_gold.py to republish missing marts.",
                )
            )

        # Observation 4: Non-negative invariants
        if non_negative_violations:
            observations.append(
                MonitoringObservation(
                    check_id="check_gold_non_negative_counts",
                    check_name="Gold Non-Negative Record Invariants",
                    component="gold",
                    environment=environment,
                    status=CheckStatus.CRITICAL,
                    severity=SeverityLevel.HIGH,
                    message=f"Negative counts detected in Gold metrics: {non_negative_violations}",
                    evidence={"violations": non_negative_violations},
                    generation_id=gen_id,
                    recommended_action="Inspect Gold analytical rollup SQL/logic for invalid negative values.",
                )
            )

        # Observation 5: Schedule-Aware Freshness
        created_at_str = manifest_data.get("created_at")
        if created_at_str:
            try:
                created_at = datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
                if created_at.tzinfo is None:
                    created_at = created_at.replace(tzinfo=timezone.utc)
                age_hours = (datetime.now(timezone.utc) - created_at).total_seconds() / 3600.0

                # Schedule-aware evaluation:
                # Scheduled live ingestion is deliberately disarmed in this project.
                # When unattended scheduling is disabled, aging is classified as INFO/WARNING, not an emergency CRITICAL.
                if age_hours > GOLD_GENERATION_CRITICAL_HOURS:
                    observations.append(
                        MonitoringObservation(
                            check_id="check_gold_generation_freshness",
                            check_name="Gold Generation Freshness",
                            component="gold",
                            environment=environment,
                            status=CheckStatus.WARNING,
                            severity=SeverityLevel.LOW,
                            message=f"Gold generation age is {age_hours:.1f} hours (> {GOLD_GENERATION_CRITICAL_HOURS}h threshold). Note: Scheduled live ingestion is currently disarmed by policy.",
                            evidence={"age_hours": round(age_hours, 1), "created_at": created_at_str, "scheduled_live_disarmed": True},
                            generation_id=gen_id,
                            recommended_action="No emergency action required while scheduled ingestion is disarmed. Execute an authorized controlled ingestion run if fresh live data is desired.",
                        )
                    )
                elif age_hours > GOLD_GENERATION_WARNING_HOURS:
                    observations.append(
                        MonitoringObservation(
                            check_id="check_gold_generation_freshness",
                            check_name="Gold Generation Freshness",
                            component="gold",
                            environment=environment,
                            status=CheckStatus.WARNING,
                            severity=SeverityLevel.LOW,
                            message=f"Gold generation is {age_hours:.1f} hours old (> {GOLD_GENERATION_WARNING_HOURS}h warning threshold).",
                            evidence={"age_hours": round(age_hours, 1), "created_at": created_at_str},
                            generation_id=gen_id,
                        )
                    )
                else:
                    observations.append(
                        MonitoringObservation(
                            check_id="check_gold_generation_freshness",
                            check_name="Gold Generation Freshness",
                            component="gold",
                            environment=environment,
                            status=CheckStatus.HEALTHY,
                            severity=SeverityLevel.INFO,
                            message=f"Gold generation is FRESH ({age_hours:.1f} hours old).",
                            evidence={"age_hours": round(age_hours, 1), "created_at": created_at_str},
                            generation_id=gen_id,
                        )
                    )
            except Exception as e:
                observations.append(
                    MonitoringObservation(
                        check_id="check_gold_generation_freshness",
                        check_name="Gold Generation Freshness",
                        component="gold",
                        environment=environment,
                        status=CheckStatus.UNKNOWN,
                        severity=SeverityLevel.LOW,
                        message=f"Could not parse generation created_at timestamp: {e}",
                        evidence={"created_at_raw": created_at_str, "error": str(e)},
                        generation_id=gen_id,
                    )
                )

        # Observation 6: Sequential Publication Architecture Boundary Note
        observations.append(
            MonitoringObservation(
                check_id="check_gold_isolation_boundary",
                check_name="Gold Publication Model Boundary",
                component="gold",
                environment=environment,
                status=CheckStatus.HEALTHY,
                severity=SeverityLevel.INFO,
                message="Gold dataset generation uses sequential Parquet writes with committed manifest marker. (Architectural note: Multi-table operations do not provide cross-dataset distributed two-phase commit).",
                evidence={"datasets_count": len(datasets_dict), "generation_id": gen_id},
                generation_id=gen_id,
            )
        )

        return observations

