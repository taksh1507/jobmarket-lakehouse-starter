# ==============================================================================
# JobMarket Lakehouse - Stage 4.2: GitHub Actions OIDC Authentication & IAM Role
# ==============================================================================

data "aws_caller_identity" "current" {}

# 1. GitHub OIDC Identity Provider (Conditional)
resource "aws_iam_openid_connect_provider" "github" {
  count           = var.enable_github_oidc && var.create_oidc_provider ? 1 : 0
  url             = "https://token.actions.githubusercontent.com"
  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = ["6938fd4d98bab03faadb97b34396831e3780aea1", "1c587693c67e40e4a86cd8ec4ffdc3234f82d242"]

  tags = {
    Project     = "JobMarketLakehouse"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

locals {
  github_oidc_arn = var.create_oidc_provider ? (
    length(aws_iam_openid_connect_provider.github) > 0 ? aws_iam_openid_connect_provider.github[0].arn : ""
  ) : "arn:aws:iam::${data.aws_caller_identity.current.account_id}:oidc-provider/token.actions.githubusercontent.com"
}

# 2. IAM Role for GitHub Actions Lakehouse Pipeline
resource "aws_iam_role" "github_actions_pipeline" {
  count = var.enable_github_oidc ? 1 : 0
  name  = "jobmarket-github-actions-pipeline-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "GitHubActionsOIDCAssume"
        Effect = "Allow"
        Principal = {
          Federated = local.github_oidc_arn
        }
        Action = "sts:AssumeRoleWithWebIdentity"
        Condition = {
          StringEquals = {
            "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          }
          StringLike = {
            "token.actions.githubusercontent.com:sub" = "repo:${var.github_repo}:ref:refs/heads/${var.github_branch}"
          }
        }
      }
    ]
  })

  tags = {
    Project     = "JobMarketLakehouse"
    Environment = var.environment
    ManagedBy   = "Terraform"
    Repository  = var.github_repo
  }
}

# 3. Least-Privilege IAM Policy for GitHub Actions
resource "aws_iam_policy" "github_actions_lakehouse_policy" {
  count       = var.enable_github_oidc ? 1 : 0
  name        = "jobmarket-github-actions-least-privilege"
  description = "Scoped policy for automated pipeline executing from GitHub Actions against dedicated Lakehouse resources"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "S3LakehouseBucketOperations"
        Effect = "Allow"
        Action = [
          "s3:GetBucketLocation",
          "s3:GetBucketVersioning",
          "s3:GetBucketOwnershipControls",
          "s3:GetBucketPublicAccessBlock",
          "s3:GetEncryptionConfiguration",
          "s3:GetLifecycleConfiguration",
          "s3:GetBucketPolicy",
          "s3:GetBucketTagging",
          "s3:ListBucket",
          "s3:ListBucketMultipartUploads"
        ]
        Resource = aws_s3_bucket.lakehouse.arn
      },
      {
        Sid    = "S3LakehouseObjectOperations"
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:GetObjectVersion",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:AbortMultipartUpload",
          "s3:ListMultipartUploadParts"
        ]
        Resource = "${aws_s3_bucket.lakehouse.arn}/*"
      },
      {
        Sid    = "GlueCatalogLakehouseAccess"
        Effect = "Allow"
        Action = [
          "glue:GetDatabase",
          "glue:GetDatabases",
          "glue:GetTable",
          "glue:GetTables",
          "glue:CreateTable",
          "glue:UpdateTable",
          "glue:DeleteTable",
          "glue:BatchCreatePartition",
          "glue:GetPartition",
          "glue:GetPartitions",
          "glue:BatchGetPartition"
        ]
        Resource = [
          "arn:aws:glue:${var.aws_region}:${data.aws_caller_identity.current.account_id}:catalog",
          "arn:aws:glue:${var.aws_region}:${data.aws_caller_identity.current.account_id}:database/${aws_glue_catalog_database.jobmarket_lakehouse.name}",
          "arn:aws:glue:${var.aws_region}:${data.aws_caller_identity.current.account_id}:table/${aws_glue_catalog_database.jobmarket_lakehouse.name}/*"
        ]
      },
      {
        Sid    = "AthenaAnalyticsWorkgroupAccess"
        Effect = "Allow"
        Action = [
          "athena:StartQueryExecution",
          "athena:StopQueryExecution",
          "athena:GetQueryExecution",
          "athena:GetQueryResults",
          "athena:GetWorkGroup",
          "athena:ListWorkGroups"
        ]
        Resource = [
          "arn:aws:athena:${var.aws_region}:${data.aws_caller_identity.current.account_id}:workgroup/jobmarket_analytics"
        ]
      }
    ]
  })
}

# 4. Attach Policy to Role
resource "aws_iam_role_policy_attachment" "github_actions_lakehouse_attach" {
  count      = var.enable_github_oidc ? 1 : 0
  role       = aws_iam_role.github_actions_pipeline[0].name
  policy_arn = aws_iam_policy.github_actions_lakehouse_policy[0].arn
}
