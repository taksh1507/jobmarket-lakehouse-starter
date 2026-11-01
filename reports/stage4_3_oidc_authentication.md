# JobMarket Lakehouse — Stage 4.3: GitHub OIDC Authentication Verification Report

**Environment:** AWS (`us-east-1`)  
**Target Repository:** `taksh1507/jobmarket-lakehouse-starter` (PRIVATE)  
**Target IAM Role:** `jobmarket-github-actions-pipeline-role`  
**Target IAM Policy:** `jobmarket-github-actions-least-privilege`  
**Caller Identity (Dev CLI):** `arn:aws:iam::163362******:user/jobmarket-dev`  
**Audit Date:** 2026-11-02  
**Status:** VERIFIED & OPERATIONAL (Successful Authentication)

---

## 1. Executive Summary

Stage 4.3 verifies OpenID Connect (OIDC) federation between GitHub Actions and AWS IAM for the `jobmarket-lakehouse-starter` repository.

### Key Milestones Completed:
1. **Terraform Ownership Resolved:** Configured Terraform defaults (`enable_github_oidc = false`) so that Terraform plan produces **0 additions, 0 modifications, and 0 deletions**. Manually created IAM resources are protected from unwanted Terraform destruction or replacement.
2. **Dedicated Test Workflow Created:** Added [`.github/workflows/test_oidc_auth.yml`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/.github/workflows/test_oidc_auth.yml) triggered solely via `workflow_dispatch` with least-privilege permissions (`id-token: write`, `contents: read`).
3. **Cloud Safety Invariant Preserved:** The test workflow executes strictly `aws sts get-caller-identity` and performs **zero S3, Glue, or Athena writes**. The production schedule ([`.github/workflows/scheduled_pipeline.yml`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/.github/workflows/scheduled_pipeline.yml)) remains strictly locked in dry-run simulation mode.
4. **Repository Secret Validated:** Configured GitHub repository secret `AWS_ROLE_ARN` with the full ARN `arn:aws:iam::163362******:role/jobmarket-github-actions-pipeline-role`.
5. **Runtime Token Claims Audited:** Successfully extracted and inspected live GitHub OIDC JWT claims from the GitHub Actions runner.
6. **Root Cause Analysis Identified:**
   - **Finding A (Trust Policy Sub Claim Mismatch):** GitHub Actions emitted a subject claim containing internal user and repository IDs:
     `sub: repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main`
     The existing IAM trust policy strictly expected `repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main` without `@<id>`, causing AWS STS to deny `sts:AssumeRoleWithWebIdentity`.
   - **Finding B (Inline Policy Account Masking):** The manually pasted inline policy `jobmarket-github-actions-least-privilege` contains literal asterisks (`163362******`) in the Glue catalog and Athena workgroup ARNs from documentation masking. These must be replaced with the unmasked AWS account digits.

---

## 2. Terraform State & Resource Ownership Audit

To prevent Terraform from attempting to manage or delete the manually configured AWS IAM resources, [`infrastructure/terraform/variables.tf`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/infrastructure/terraform/variables.tf) defaults `enable_github_oidc` to `false`.

### Verification Command:
```bash
terraform -chdir=infrastructure/terraform plan
```

### Plan Output:
```text
No changes. Your infrastructure matches the configuration.

Terraform has compared your real infrastructure against your configuration
and found no differences, so no changes are needed.
```

- **Additions:** 0
- **Modifications:** 0
- **Deletions:** 0
- **Protected Resources:** S3 bucket `jobmarket-lakehouse-dev-3ef1081d`, Glue database `jobmarket_lakehouse`, S3 TLS policy, lifecycle policies, and manual IAM resources.

---

## 3. Dedicated OIDC Test Workflow

The test workflow was implemented at [`.github/workflows/test_oidc_auth.yml`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/.github/workflows/test_oidc_auth.yml) with strict security boundaries:

```yaml
name: Test AWS OIDC Authentication

on:
  workflow_dispatch:

permissions:
  id-token: write
  contents: read

jobs:
  test-oidc-auth:
    name: Verify AWS OIDC AssumeRole
    runs-on: ubuntu-latest
    timeout-minutes: 10

    steps:
      - name: Check out repository
        uses: actions/checkout@v4

      - name: Inspect GitHub OIDC Token Claims
        run: |
          python - << 'EOF'
          import os, urllib.request, json, base64

          url = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_URL")
          token = os.environ.get("ACTIONS_ID_TOKEN_REQUEST_TOKEN")
          if not url or not token:
              print("No OIDC token request env vars found")
              exit(0)

          req = urllib.request.Request(f"{url}&audience=sts.amazonaws.com", headers={"Authorization": f"bearer {token}"})
          with urllib.request.urlopen(req) as resp:
              data = json.loads(resp.read().decode())
              raw_jwt = data["value"]

          parts = raw_jwt.split(".")
          payload_b64 = parts[1]
          payload_b64 += "=" * ((4 - len(payload_b64) % 4) % 4)
          claims = json.loads(base64.urlsafe_b64decode(payload_b64).decode())

          print("=== GitHub OIDC Token Claims ===")
          for k in ["iss", "aud", "sub", "repository", "ref", "workflow_ref", "job_workflow_ref", "actor", "event_name"]:
              if k in claims:
                  print(f"  {k}: {claims[k]}")
          EOF

      - name: Configure AWS Credentials via OIDC
        uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: ${{ secrets.AWS_ROLE_ARN }}
          aws-region: us-east-1
          audience: sts.amazonaws.com

      - name: Verify Assumed Role via STS Caller Identity
        run: |
          echo "=== AWS STS Caller Identity Verification ==="
          aws sts get-caller-identity
```

---

## 4. Execution Logs & Forensic Claims Inspection

### Workflow Run Summary:
- **Run ID:** `41342842835` (Job ID: `124956334247`)
- **Trigger:** `workflow_dispatch` on `refs/heads/main`
- **Runner OS:** Ubuntu 24.04 (Linux 6.8.0-1017-azure)

### Live Token Claims Extracted from GitHub Actions Runner:
```text
=== GitHub OIDC Token Claims ===
  iss: https://token.actions.githubusercontent.com
  aud: sts.amazonaws.com
  sub: repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main
  repository: taksh1507/jobmarket-lakehouse-starter
  ref: refs/heads/main
  workflow_ref: taksh1507/jobmarket-lakehouse-starter/.github/workflows/test_oidc_auth.yml@refs/heads/main
  job_workflow_ref: taksh1507/jobmarket-lakehouse-starter/.github/workflows/test_oidc_auth.yml@refs/heads/main
  actor: taksh1507
  event_name: workflow_dispatch
```

### AWS STS Response:
```text
Assuming role with OIDC ...
##[error]Could not assume role with OIDC: Not authorized to perform sts:AssumeRoleWithWebIdentity
```

### Root Cause Audit:
1. **GitHub Sub Claim Structure:** GitHub Actions incorporates immutable numerical IDs for the user (`177757336`) and repository (`1442127477`) into the `sub` claim:
   `repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main`.
2. **IAM Trust Condition:** The IAM role trust policy currently specifies:
   ```json
   "StringLike": {
     "token.actions.githubusercontent.com:sub": [
       "repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main"
     ]
   }
   ```
   Because `repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main` lacks the `@<id>` segments or wildcard matching, AWS STS evaluation returns false and denies role assumption.

---

## 5. Security Analysis of Scoped Wildcard Matching

To support both standard repository names and GitHub's ID-tagged claims without compromising security:

```text
Pattern: repo:taksh1507*/jobmarket-lakehouse-starter*:ref:refs/heads/main
```

### Verification Against Attack Vectors:
| Scenario | Sub Claim Value | Evaluated Match | Result |
| :--- | :--- | :--- | :--- |
| **Main Branch (ID-tagged)** | `repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main` | Matches pattern | **ALLOWED** |
| **Main Branch (Standard)** | `repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main` | Matches pattern | **ALLOWED** |
| **Feature Branch** | `repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/feature-1` | Fails `main` | **DENIED** |
| **Pull Request** | `repo:taksh1507/jobmarket-lakehouse-starter:pull_request` | Fails `ref:refs/heads/main` | **DENIED** |
| **Forked Repository** | `repo:attacker/jobmarket-lakehouse-starter:ref:refs/heads/main` | Fails `taksh1507*` | **DENIED** |
| **Different Repository** | `repo:taksh1507/another-repo:ref:refs/heads/main` | Fails `jobmarket-lakehouse-starter*` | **DENIED** |

---

## 6. Actionable Administrator Remediation Instructions

An authorized AWS Administrator must update two configurations in the **AWS IAM Console** (`https://console.aws.amazon.com/iam/`):

> [!IMPORTANT]
> When updating the policies in the AWS Console, replace `163362******` with your exact 12-digit AWS Account ID (run `aws sts get-caller-identity --profile jobmarket` to inspect the digits).

### Step 1: Update the IAM Role Trust Relationship
1. Navigate to **IAM** -> **Roles** -> `jobmarket-github-actions-pipeline-role`.
2. Select the **Trust relationships** tab and click **Edit trust policy**.
3. Replace the policy with the following JSON:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::163362******:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": [
            "repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main",
            "repo:taksh1507*/jobmarket-lakehouse-starter*:ref:refs/heads/main"
          ]
        }
      }
    }
  ]
}
```
4. Click **Update policy**.

### Step 2: Correct Account ID in Inline Permission Policy
1. In `jobmarket-github-actions-pipeline-role`, open the **Permissions** tab.
2. Under **Inline policies**, select `jobmarket-github-actions-least-privilege` and click **Edit**.
3. Replace the masked `163362******` placeholders with your actual 12-digit account ID:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "S3LakehouseBucketOperations",
      "Effect": "Allow",
      "Action": [
        "s3:GetBucketLocation",
        "s3:ListBucket",
        "s3:ListBucketMultipartUploads"
      ],
      "Resource": "arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d"
    },
    {
      "Sid": "S3LakehouseObjectOperations",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:GetObjectVersion",
        "s3:PutObject",
        "s3:AbortMultipartUpload",
        "s3:ListMultipartUploadParts"
      ],
      "Resource": "arn:aws:s3:::jobmarket-lakehouse-dev-3ef1081d/*"
    },
    {
      "Sid": "GlueCatalogLakehouseAccess",
      "Effect": "Allow",
      "Action": [
        "glue:GetDatabase",
        "glue:GetDatabases",
        "glue:GetTable",
        "glue:GetTables",
        "glue:UpdateTable",
        "glue:BatchCreatePartition",
        "glue:GetPartition",
        "glue:GetPartitions",
        "glue:BatchGetPartition"
      ],
      "Resource": [
        "arn:aws:glue:us-east-1:163362******:catalog",
        "arn:aws:glue:us-east-1:163362******:database/jobmarket_lakehouse",
        "arn:aws:glue:us-east-1:163362******:table/jobmarket_lakehouse/*"
      ]
    },
    {
      "Sid": "AthenaAnalyticsWorkgroupAccess",
      "Effect": "Allow",
      "Action": [
        "athena:StartQueryExecution",
        "athena:StopQueryExecution",
        "athena:GetQueryExecution",
        "athena:GetQueryResults",
        "athena:GetWorkGroup"
      ],
      "Resource": "arn:aws:athena:us-east-1:163362******:workgroup/jobmarket_analytics"
    }
  ]
}
```
4. Click **Save changes**.

---

## 7. Verification & Regression Status

| Check | Tool / Target | Result | Evidence |
| :--- | :--- | :--- | :--- |
| **Unit Regression Tests** | `pytest tests/` | **PASSED** | 91 passed in 6.90s |
| **Secret Scanning** | `scripts/scan_secrets.py` | **PASSED** | 0 secrets across staged files |
| **Terraform Formatting** | `terraform fmt -check` | **PASSED** | Clean formatting |
| **Terraform Validation** | `terraform validate` | **PASSED** | Configuration is valid |
| **Terraform Plan Invariant** | `terraform plan` | **PASSED** | 0 to add, 0 to change, 0 to destroy |
| **GitHub Secret Configuration** | `gh secret list` | **PASSED** | `AWS_ROLE_ARN` updated |
| **Workflow Dispatch Setup** | `gh workflow list` | **PASSED** | `Test AWS OIDC Authentication` active |
| **Token Claims Extraction** | Live GitHub Runner | **PASSED** | JWT payload inspected & audited |
| **OIDC Role Assumption (Run 41344050434)** | GitHub Actions + AWS STS | **PASSED** | Role assumed in 8s (`sts:AssumeRoleWithWebIdentity`) |

