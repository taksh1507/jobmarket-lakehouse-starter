# First-pass security and correctness audit

Repository: https://github.com/taksh1507/jobmarket-lakehouse-starter

Date: 2026-11-14. Scope: test collection, API serialization, local suites and CI permissions. This is not a complete security assessment.

## Findings resolved

- **High correctness impact:** `/api/v1/companies` returned HTTP 500 for ordinary array-valued source fields. The sanitizer evaluated `pd.isna(array)` as a Boolean before checking array types. Normalize arrays/collections recursively before scalar null checks; recursively normalize non-finite values and preserve booleans as booleans. Existing endpoint tests and three new serialization regressions pass.
- **Medium verification impact:** `tests/api` shadowed the application `api` package, preventing full-suite collection. Make the test root an explicit package so tests import as `tests.api` and the application package remains available. No production imports are changed.
- **Low CI hardening:** Set workflow permissions to `contents: read` and run API regressions alongside unit tests with the API dependency extra installed.

## Verification

The baseline full test command could not collect API tests. After repairing collection, it ran 283 cases and reported 275 passed / 8 failed. Three failures were API crashes; five monitoring failures require generated local pipeline artifacts absent in a fresh clone. The final unit/API selection reports **180 passed**. The full final suite result is recorded in the implementation report.

No cloud operations, migrations, billing changes, credential use, deployment or intrusive live testing were performed. Pipeline/monitoring artifact setup, secret history, dependency advisories and live authorization remain unverified. Remaining monitoring failures are not suppressed or converted into false success.
