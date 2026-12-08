# Dashboard Fixtures & Demo Mode

This directory provides deterministic synthetic Gold analytical fixtures for the JobMarket Intelligence dashboard.

### Usage

Set the environment variable:

```powershell
$env:JOBMARKET_DATA_MODE = "demo"
uvicorn api.main:app --port 8010
```

Or run via Python:

```python
from dashboard.fixtures.demo_fixtures import generate_demo_gold_datasets, get_demo_manifest
datasets = generate_demo_gold_datasets()
```

### Characteristics
- All 10 Gold dataset contracts are satisfied with 100% schema compliance.
- No network or AWS calls required.
- Clearly displays `[DEMO MODE]` status badge in dashboard header.

