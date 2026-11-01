# ==============================================================================
# JobMarket Lakehouse - Stage 3: AWS Glue Data Catalog & Amazon Athena
# ==============================================================================

# 1. AWS Glue Catalog Database
resource "aws_glue_catalog_database" "jobmarket_lakehouse" {
  name        = "jobmarket_lakehouse"
  description = "AWS Glue Catalog Database for JobMarket Lakehouse (Apache Iceberg Silver & Gold tables)"

  parameters = {
    "classification" = "iceberg"
    "Environment"    = var.environment
    "Project"        = "JobMarketLakehouse"
  }
}

# 2. Amazon Athena Workgroup with FinOps Guardrails
resource "aws_athena_workgroup" "jobmarket" {
  count       = var.manage_athena_workgroup ? 1 : 0
  name        = "jobmarket_analytics"
  description = "Dedicated Athena workgroup for JobMarket Lakehouse with 1GB scan limits for FinOps protection"
  state       = "ENABLED"


  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true
    bytes_scanned_cutoff_per_query     = 1073741824 # 1 GB limit per query (max $0.005 per query)

    result_configuration {
      output_location = "s3://${aws_s3_bucket.lakehouse.bucket}/athena-results/"

      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }

  tags = {
    Project     = "JobMarketLakehouse"
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# 3. IAM Execution Role for Optional On-Demand AWS Glue Spark Jobs
resource "aws_iam_role" "glue_job_role" {
  count = var.enable_glue_spark_role ? 1 : 0
  name  = "jobmarket-glue-lakehouse-role"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Action = "sts:AssumeRole"
        Effect = "Allow"
        Principal = {
          Service = "glue.amazonaws.com"
        }
      }
    ]
  })

  tags = {
    Project     = "JobMarketLakehouse"
    Environment = var.environment
  }
}

# 4. Least-Privilege IAM Policy for AWS Glue
resource "aws_iam_policy" "glue_lakehouse_policy" {
  count       = var.enable_glue_spark_role ? 1 : 0
  name        = "jobmarket-glue-least-privilege"
  description = "Restricted policy for Glue ETL accessing the dedicated JobMarket S3 bucket and Glue Catalog"

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "S3LakehouseAccess"
        Effect = "Allow"
        Action = [
          "s3:GetObject",
          "s3:PutObject",
          "s3:DeleteObject",
          "s3:ListBucket"
        ]
        Resource = [
          aws_s3_bucket.lakehouse.arn,
          "${aws_s3_bucket.lakehouse.arn}/*"
        ]
      },
      {
        Sid    = "GlueCatalogAccess"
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
          "arn:aws:glue:us-east-1:*:catalog",
          "arn:aws:glue:us-east-1:*:database/jobmarket_lakehouse",
          "arn:aws:glue:us-east-1:*:table/jobmarket_lakehouse/*"
        ]
      },
      {
        Sid    = "CloudWatchLogging"
        Effect = "Allow"
        Action = [
          "logs:CreateLogGroup",
          "logs:CreateLogStream",
          "logs:PutLogEvents"
        ]
        Resource = [
          "arn:aws:logs:us-east-1:*:log-group:/aws-glue/jobs/*"
        ]
      }
    ]
  })
}

# 5. Attach Policy to Glue Role
resource "aws_iam_role_policy_attachment" "glue_lakehouse_attach" {
  count      = var.enable_glue_spark_role ? 1 : 0
  role       = aws_iam_role.glue_job_role[0].name
  policy_arn = aws_iam_policy.glue_lakehouse_policy[0].arn
}

