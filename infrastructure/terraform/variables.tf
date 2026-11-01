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



