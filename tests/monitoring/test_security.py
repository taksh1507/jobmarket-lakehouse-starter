"""
tests/monitoring/test_security.py

Security and privacy verification for monitoring reports, logs, and diagnostic snapshots.
"""
import re
from monitoring.engine import MonitoringEngine
from monitoring.reports.exporters import ReportExporter
from monitoring.severity import MonitoringMode


def test_monitoring_reports_zero_credentials_leakage(tmp_path):
    """Verify generated JSON and Markdown reports do not leak AWS keys or tokens."""
    engine = MonitoringEngine(mode=MonitoringMode.OFFLINE)
    snapshot = engine.run()

    exporter = ReportExporter(output_dir=tmp_path)
    json_path = exporter.export_json(snapshot)
    md_path = exporter.export_markdown(snapshot)

    with open(json_path, "r", encoding="utf-8") as f:
        json_text = f.read()
    with open(md_path, "r", encoding="utf-8") as f:
        md_text = f.read()

    # AWS Secret Access Key pattern (40 base64 chars)
    # AWS Access Key ID pattern (AKIA...)
    # GitHub Personal Access Token pattern (ghp_...)
    secret_patterns = [
        r"AKIA[0-9A-Z]{16}",
        r"ghp_[0-9a-zA-Z]{36}",
        r"aws_secret_access_key\s*=\s*[^\s]+",
    ]

    for pat in secret_patterns:
        assert not re.search(pat, json_text), f"Potential credential leak detected in JSON: {pat}"
        assert not re.search(pat, md_text), f"Potential credential leak detected in Markdown: {pat}"


def test_monitoring_reports_mask_account_ids(tmp_path):
    """Verify full 12-digit AWS account IDs are not exposed in plaintext."""
    exporter = ReportExporter(output_dir=tmp_path)
    engine = MonitoringEngine(mode=MonitoringMode.OFFLINE)
    snapshot = engine.run()
    json_path = exporter.export_json(snapshot)

    with open(json_path, "r", encoding="utf-8") as f:
        text = f.read()

    # Ensure any 12-digit AWS account ID with 163362 prefix is never exposed unmasked
    import re
    assert not re.search(r"163362\d{6}", text)

