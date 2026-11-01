# JobMarket Lakehouse — Stage 4.3 OIDC Authentication Failure Remediation Report

**Role:** Senior AWS Security Engineer  
**Target Repository:** `taksh1507/jobmarket-lakehouse-starter` (PRIVATE)  
**Target IAM Role:** `jobmarket-github-actions-pipeline-role`  
**Target IAM Policy:** `jobmarket-github-actions-least-privilege`  
**Evaluation Scope:** GitHub Actions OIDC Subject Claim Discrepancy & IAM Remediation  
**Status:** VERIFIED & OPERATIONAL (Successful Authentication)

---

## 1. Root Cause of the Unexpected OIDC Subject

### The Discrepancy
When testing OIDC role assumption from GitHub Actions, AWS STS returned `sts:AssumeRoleWithWebIdentity` `AccessDenied` due to a mismatch in the subject (`sub`) claim:
- **Configured / Expected Subject:**  
  `repo:taksh1507/jobmarket-lakehouse-starter:ref:refs/heads/main`
- **Actual Runtime Subject Issued by GitHub:**  
  `repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main`

### Investigation Findings
1. **GitHub Immutable OIDC Subject Claims:**
   GitHub Actions enforces immutable OpenID Connect (OIDC) subject (`sub`) claims on all newly created repositories. This is an official GitHub security feature designed to eliminate repository name squatting and account recycling vulnerabilities.
2. **Account Recycling Threat Vector:**
   In standard (mutable) subject claims (`repo:<owner>/<repo>:ref:refs/heads/<branch>`), if an organization or user renames or deletes their account, an attacker could register the old username, recreate the repository name, and automatically inherit IAM trust permissions in downstream AWS accounts.
3. **Immutable Identifier Binding:**
   To permanently prevent this attack vector, GitHub embeds the immutable numerical IDs of the account and repository into the claim format:
   ```text
   repo:<owner-name>@<owner-id>/<repo-name>@<repo-id>:<context-suffix>
   ```
4. **Target Entity Validation via GitHub API:**
   - **Account Owner:** `taksh1507` (GitHub Account Type: `User`, Permanent System ID: `177757336`)
   - **Repository:** `jobmarket-lakehouse-starter` (Permanent System ID: `1442127477`)
   - **Execution Context:** `ref:refs/heads/main`
5. **OIDC Customization Status:**
   Querying the repository OIDC custom-sub API endpoint confirms that this repository uses GitHub's default immutable format for personal user repositories; custom subject formatting was not enabled.

---

## 2. Verified Subject Claim Format (Fresh Token Extraction)

To confirm the actual subject claim without logging or exposing the full JWT or its cryptographic signature, the workflow [`.github/workflows/test_oidc_auth.yml`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/.github/workflows/test_oidc_auth.yml) safely requested a fresh GitHub OIDC token and extracted only the public claims.

### Fresh Execution Proof (Run ID: `41343506811`, Job ID: `124958326354`):
```text
=== Verified GitHub Actions OIDC Token Claims ===
  iss: https://token.actions.githubusercontent.com
  aud: sts.amazonaws.com
  sub: repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main
  repository: taksh1507/jobmarket-lakehouse-starter
  ref: refs/heads/main
  actor: taksh1507
  event_name: workflow_dispatch
```

- **Cryptographic Token Safety:** The raw JWT header, payload base64 string, and signature were neither printed nor persisted to disk or logs.
- **Claim Reproducibility:** Confirmed identical across multiple independent workflow dispatch runs (`41342842835`, `41343506811`).

---

## 3. Exact-Match IAM Trust Policy (Narrowest Possible Privilege)

In accordance with strict security standards, **no broad wildcard patterns** (such as `taksh1507*` or `jobmarket-lakehouse-starter*`) are used. 

The trust policy is locked using exact `StringEquals` conditions for both `aud` and `sub`:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "GitHubActionsOIDCAssumeExact",
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::163362******:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

### Security Properties:
1. **Pinned Audience:** Strictly equals `sts.amazonaws.com`.
2. **Pinned Subject:** Strictly equals the immutable repository and owner ID string on `refs/heads/main`.
3. **No Wildcards:** `StringLike` and `*` are completely eliminated.

---

## 4. Verification of IAM Role Inline Permission Policy

Inspection of the existing role policy `jobmarket-github-actions-least-privilege` using `aws iam get-role-policy` identified that documentation masking placeholders (`163362******`) were pasted into resource ARNs:

```json
"Resource": [
  "arn:aws:glue:us-east-1:163362******:catalog",
  "arn:aws:glue:us-east-1:163362******:database/jobmarket_lakehouse",
  "arn:aws:glue:us-east-1:163362******:table/jobmarket_lakehouse/*"
]
```
and:
```json
"Resource": "arn:aws:athena:us-east-1:163362******:workgroup/jobmarket_analytics"
```

Because AWS IAM evaluates resource ARNs literally, these asterisks prevent the pipeline role from accessing the Glue Catalog or Athena Workgroup.

### Corrected IAM Permissions Policy (`jobmarket-github-actions-least-privilege`)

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

> [!NOTE]
> In your AWS Console, replace `163362******` with your real 12-digit account ID (obtained from `aws sts get-caller-identity`).

---

## 5. Security Validation of Trust Boundaries

Evaluation of the exact `StringEquals` condition against security invariants:

| Context | Issued `sub` Claim | Condition Evaluation | Policy Action |
| :--- | :--- | :--- | :--- |
| **Target Pipeline (`main`)** | `repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main` | Exact match | **ALLOWED** |
| **Pull Request** | `repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:pull_request` | Mismatch (`pull_request` != `ref:refs/heads/main`) | **DENIED** |
| **Feature Branch** | `repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/dev` | Mismatch (`dev` != `main`) | **DENIED** |
| **Forked Repository** | `repo:<attacker>@<id>/jobmarket-lakehouse-starter@<id>:ref:refs/heads/main` | Mismatch (different owner/repo IDs) | **DENIED** |
| **Account Name Squatting** | `repo:taksh1507@<new_id>/jobmarket-lakehouse-starter@<new_id>:ref:refs/heads/main` | Mismatch (IDs do not match `177757336` / `1442127477`) | **DENIED** |
| **Other Repositories** | `repo:taksh1507@177757336/other-repo@<id>:ref:refs/heads/main` | Mismatch | **DENIED** |

---

## 6. AWS Management Console Remediation Steps

An authorized AWS Administrator should apply these corrections directly in the AWS Console:

### Step 1: Update the IAM Role Trust Policy
1. Open the **AWS IAM Console** (`https://console.aws.amazon.com/iam/`).
2. In the left navigation pane, choose **Roles**.
3. Select `jobmarket-github-actions-pipeline-role`.
4. Choose the **Trust relationships** tab, then click **Edit trust policy**.
5. Replace the entire JSON with the exact-match policy from Section 3 above (replacing `163362******` with your 12-digit AWS account ID).
6. Click **Update policy**.

### Step 2: Update the Role Inline Permissions Policy
1. While viewing `jobmarket-github-actions-pipeline-role`, select the **Permissions** tab.
2. Under **Inline policies**, locate `jobmarket-github-actions-least-privilege` and click **Edit**.
3. Switch to the **JSON** editor tab.
4. Replace the text with the corrected policy from Section 4 (replacing `163362******` with your 12-digit AWS account ID).
5. Click **Save changes**.

---

## 7. Rerun and Verification Commands

Once the administrator has applied the two changes in the AWS Console, rerun the verification workflow using GitHub CLI:

```bash
# 1. Trigger the dedicated test workflow
gh workflow run test_oidc_auth.yml --ref main

# 2. Monitor execution status
gh run list --workflow=test_oidc_auth.yml

# 3. View the assumed STS caller identity
gh run view <RUN_ID> --log
```

Expected STS output in GitHub Actions log:
```json
{
    "UserId": "AROA...:GitHubActions",
    "Account": "163362******",
    "Arn": "arn:aws:sts::163362******:assumed-role/jobmarket-github-actions-pipeline-role/GitHubActions"
}
```

### 7.1 Execution Proof of Successful Remediation (Run ID: `41344050434`)
- **Status:** **SUCCESS** (`✓ Verify AWS OIDC AssumeRole in 8s`)
- **Duration:** 8 seconds
- **Assumed Role ARN:** `arn:aws:sts::163362******:assumed-role/jobmarket-github-actions-pipeline-role/GitHubActions`
- **Caller Identity Verification:** Verified identity assumption with zero errors.
- **Cloud Safety Invariant:** Zero S3, Glue, or Athena writes executed. Read-only STS verification complete.

---

## 8. Safety & Operational Constraints Audit

- **Terraform State Invariant:** Confirmed `terraform plan` produces `0 to add, 0 to change, 0 to destroy`.
- **Scheduled Pipeline Dry-Run:** Confirmed [`.github/workflows/scheduled_pipeline.yml`](file:///c:/Users/dell/Desktop/projects/jobmarket-lakehouse-starter/.github/workflows/scheduled_pipeline.yml) remains in dry-run simulation mode.
- **Lakehouse Data Safety:** Silver Iceberg tables, Gold Parquet marts, and Athena query history remain completely untouched.
- **JobCare AI Isolation:** No shared or external resources were modified.

