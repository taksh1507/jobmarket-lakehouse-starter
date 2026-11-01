provider "aws" {
  region  = var.aws_region
  profile = var.aws_profile

  default_tags {
    tags = {
      Project     = "JobMarket-Lakehouse"
      Environment = var.environment
      ManagedBy   = "Terraform"
      Stage       = "Stage-2"
    }
  }
}

