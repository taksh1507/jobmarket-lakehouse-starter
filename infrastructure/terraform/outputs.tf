output "lakehouse_bucket_name" {
  description = "The dedicated private Lakehouse S3 bucket name"
  value       = aws_s3_bucket.lakehouse.id
}

output "lakehouse_bucket_arn" {
  description = "The ARN of the Lakehouse S3 bucket"
  value       = aws_s3_bucket.lakehouse.arn
}

output "aws_region" {
  description = "The AWS Region where the bucket is deployed"
  value       = var.aws_region
}

output "lakehouse_prefixes" {
  description = "The configured Lakehouse prefixes"
  value       = local.prefixes
}

output "glue_database_name" {
  description = "The AWS Glue Catalog Database name"
  value       = aws_glue_catalog_database.jobmarket_lakehouse.name
}

output "athena_workgroup_name" {
  description = "The dedicated Amazon Athena Workgroup name"
  value       = var.manage_athena_workgroup ? aws_athena_workgroup.jobmarket[0].name : "jobmarket_analytics"
}


output "glue_execution_role_arn" {
  description = "The IAM execution role ARN for AWS Glue jobs (if enabled)"
  value       = var.enable_glue_spark_role ? aws_iam_role.glue_job_role[0].arn : null
}

output "github_actions_pipeline_role_arn" {
  description = "The IAM role ARN for GitHub Actions automated pipeline (if enabled)"
  value       = var.enable_github_oidc ? aws_iam_role.github_actions_pipeline[0].arn : null
}



