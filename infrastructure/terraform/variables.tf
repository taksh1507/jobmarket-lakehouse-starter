variable "aws_region" {
  description = "Target AWS Region for deployment"
  type        = string
  default     = "us-east-1"
}

variable "aws_profile" {
  description = "AWS CLI profile name for deployment"
  type        = string
  default     = "jobmarket"
}

variable "environment" {
  description = "Deployment environment (e.g. dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "bucket_prefix" {
  description = "Prefix for the S3 bucket name (will append environment and unique random suffix)"
  type        = string
  default     = "jobmarket-lakehouse"
}

variable "enable_glue_spark_role" {
  description = "Whether to provision the AWS Glue IAM execution role and policy (set to false for local/serverless compute)"
  type        = bool
  default     = false
}

variable "manage_athena_workgroup" {
  description = "Whether to manage the Athena workgroup in Terraform (set to false when managed via AWS CLI / lacking athena:ListTagsForResource)"
  type        = bool
  default     = false
}

variable "enable_github_oidc" {
  description = "Whether to provision GitHub Actions OIDC provider, IAM role, and policy"
  type        = bool
  default     = false
}

variable "create_oidc_provider" {
  description = "Whether to create the aws_iam_openid_connect_provider (set false if token.actions.githubusercontent.com already exists in AWS account)"
  type        = bool
  default     = true
}

variable "github_repo" {
  description = "GitHub repository path in <owner>/<repo> format for OIDC trust scoping"
  type        = string
  default     = "taksh1507/jobmarket-lakehouse-starter"
}

variable "github_branch" {
  description = "Target GitHub branch allowed to assume the IAM pipeline role"
  type        = string
  default     = "main"
}

variable "github_oidc_sub" {
  description = "Exact GitHub OIDC subject string for token.actions.githubusercontent.com:sub"
  type        = string
  default     = "repo:taksh1507@177757336/jobmarket-lakehouse-starter@1442127477:ref:refs/heads/main"
}




