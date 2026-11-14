# Publication preparation

The integrated dashboard reuses the existing S3 Gold deployment. Nothing here
creates infrastructure or starts ingestion. The optional public collector is disabled.

## Hosting choice

For this implementation, prefer an existing AWS Linux application host with a
persistent disk: FastAPI reads immutable generation directories and a separate
worker polls S3. Vercel is suitable for the static frontend, but its function
filesystem is read-only apart from temporary scratch storage, so it cannot host
this persistent cache/worker unchanged. Splitting Vercel frontend and AWS API
adds routing and authentication configuration. See [Vercel runtimes](https://vercel.com/docs/functions/runtimes).

No existing application host was identified in the repository. A host, hostname,
certificate and approved viewer list remain decisions before publication. Reuse
an available host first; a new host requires separate cost authorization.

## Verified local Windows startup

The old `.venv_spark` was preserved; its Python 3.11 interpreter is missing.
An isolated `.venv_dashboard` was installed using available Python 3.14.
Windows Application Control blocks its newly downloaded Arrow 26 DLLs.
The following uses the installed, working Arrow 25 / Pandas 3.0 environment via
PYTHONPATH. This is a local workaround, not a production requirement.

```powershell
$env:PYTHONPATH="$PWD;C:/Users/dell/AppData/Roaming/Python/Python314/site-packages;$PWD/src"
.venv_dashboard/Scripts/python.exe scripts/sync_dashboard_gold.py --profile jobmarket --bucket jobmarket-lakehouse-dev-3ef1081d --region us-east-1
$env:JOBMARKET_DATA_MODE='live'
.venv_dashboard/Scripts/python.exe -m uvicorn api.main:app --host 127.0.0.1 --port 8010
# Separate terminal, same root and PYTHONPATH:
.venv_dashboard/Scripts/python.exe scripts/refresh_dashboard_gold.py --profile jobmarket --interval 300
# Separate terminal:
cd frontend
npm.cmd ci --cache ../.cache/npm
npm.cmd run dev -- --host 127.0.0.1
```

Open http://127.0.0.1:5173/overview. Select Server configuration if an older
browser has saved a Demo preference. Browser Refresh only reads the API.
Streamlit remains `python -m streamlit run dashboard/app.py` in an environment
with its existing dependencies; it was not replaced.

## Production commands for review only

On the chosen existing Linux host, place this branch at `/srv/jobmarket` and
use a dedicated `jobmarket` service account. Install Python 3.11+ and Node 24.

```bash
cd /srv/jobmarket
python3 -m venv .venv
.venv/bin/python -m pip install -e '.[analytics,api]'
cd frontend
npm ci
npm run build
cd ..
mkdir -p .cache/jobmarket
# Securely provision /etc/jobmarket/dashboard.env from the example.
# Give jobmarket ownership of .cache/jobmarket and read access to source/venv.
# With an approved host role, bootstrap once (empty profile uses role chain):
.venv/bin/python scripts/sync_dashboard_gold.py --profile ''
# After host, TLS and audience approval, install the two supplied service units.
sudo systemctl daemon-reload
sudo systemctl enable --now jobmarket-api jobmarket-sync
sudo systemctl restart jobmarket-api jobmarket-sync
sudo journalctl -u jobmarket-api -u jobmarket-sync -f
```

Review `deployment/nginx.conf`; replace the example domain and certificate paths.
Provision the password file outside source with an approved viewer list (or
replace Basic authentication with the organization's authenticated gateway).
Run `nginx -t` before reload. HTTP redirects to HTTPS; API is loopback-only,
same-origin proxying needs no added CORS origins, and SPA routes fall back to
index.html. No API secret is injected into a public proxy. An optional backend
API key needs a server-only proxy header configured separately; never VITE_*.
Keep port 8010 inaccessible from the network. Health probes run locally at
`/health/live` and `/health/ready`; a stale generation is valid but visibly stale.

## Server AWS access

Use a dedicated existing host role with read access only to the committed
manifest and the ten `gold/<dataset>/<dataset>.parquet` keys in
`jobmarket-lakehouse-dev-3ef1081d`. The synchronizer needs S3 GetObject and
GetObjectVersion (HEAD uses object read permission); it does not need writes,
Athena, Glue, ingestion permissions, or a public bucket. Current objects use
AES256 encryption, so KMS decryption is not currently needed. Review effective
permissions before enabling services. Do not transfer developer credentials.

To derive a reviewable baseline from code using the AWS IAM skill workflow:

```bash
uvx iam-policy-autopilot@latest generate-policies --help
AWS_ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
uvx iam-policy-autopilot@latest generate-policies /srv/jobmarket/scripts/sync_dashboard_gold.py --region us-east-1 --account "$AWS_ACCOUNT_ID" --service-hints s3 --pretty
```

Confirm the installed tool supports these flags, then restrict generated
resources to the above keys. This command was prepared, not executed.
No IAM policy or role has been created or modified by this task.

## Refresh operations

`JOBMARKET_SYNC_INTERVAL_SECONDS` or `--interval` configures polling (default
300 seconds). OS-owned locks reject overlapping workers and synchronizations,
and release after termination. SDK retries use bounded timeouts; failed worker
attempts back off 5, 10, 20 seconds up to the configured interval. Exceptions
are logged with tracebacks to the service journal; `/api/v1/sync/status` exposes
last attempt/success, error category, failure count and next attempt without
credentials or exception text. The dashboard exposes S3 status separately from
Stage 7 monitoring and real generation freshness.

Failures never promote a pointer. Re-sync creates a new immutable directory;
readers retain the previous directory. API polling reloads the entire validated
bundle on pointer change without restart. Retain old directories while readers
may hold them; no automatic cache deletion is configured. Plan disk retention
after measuring generation volume. Restart with systemctl as above; on Windows
restart the documented API/worker commands in separate terminals.

## Publication gate

Review the integration report and reconciliation artifact. Confirm hosting,
domain/TLS, audience authentication, server read role, and disk ownership.
The existing November 2 Gold generation is stale; synchronization does not
ingest new jobs or pretend its timestamp is current. Linux systemd/nginx runtime
validation requires the selected host. Do not push, merge, deploy or create
billable resources until explicitly authorized.
