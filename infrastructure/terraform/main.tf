# Random unique suffix to guarantee global S3 namespace uniqueness
resource "random_id" "bucket_suffix" {
  byte_length = 4
}

locals {
  bucket_name = "${var.bucket_prefix}-${var.environment}-${random_id.bucket_suffix.hex}"
  prefixes = [
    "bronze/",
    "silver/",
    "gold/",
    "manifests/",
    "checkpoints/",
    "logs/",
    "athena-results/"
  ]
}

# Dedicated Private Lakehouse S3 Bucket
resource "aws_s3_bucket" "lakehouse" {
  bucket        = local.bucket_name
  force_destroy = false

  tags = {
    Name = local.bucket_name
    Tier = "DataLake"
  }
}

# Ownership controls: enforce BucketOwnerEnforced (disables ACLs securely)
resource "aws_s3_bucket_ownership_controls" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

# Block all public access
resource "aws_s3_bucket_public_access_block" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# Server-Side Encryption with Amazon S3 managed keys (SSE-S3 / AES256 - no extra KMS charges)
resource "aws_s3_bucket_server_side_encryption_configuration" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# Bucket versioning for data lineage and recovery
resource "aws_s3_bucket_versioning" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id

  versioning_configuration {
    status = "Enabled"
  }
}

# Cost-protective lifecycle configuration
resource "aws_s3_bucket_lifecycle_configuration" "lakehouse" {
  bucket = aws_s3_bucket.lakehouse.id

  # Rule 1: Clean up aborted multipart uploads to eliminate hidden storage costs
  rule {
    id     = "abort-incomplete-multipart-uploads"
    status = "Enabled"

    filter {}

    abort_incomplete_multipart_upload {
      days_after_initiation = 7
    }
  }

  # Rule 2: Expire Athena query results after 14 days
  rule {
    id     = "expire-athena-results"
    status = "Enabled"

    filter {
      prefix = "athena-results/"
    }

    expiration {
      days = 14
    }
  }

  # Rule 3: Expire ingestion logs after 90 days
  rule {
    id     = "expire-ingestion-logs"
    status = "Enabled"

    filter {
      prefix = "logs/"
    }

    expiration {
      days = 90
    }
  }

  # Rule 4: Expire non-current object versions after 30 days
  rule {
    id     = "expire-noncurrent-versions"
    status = "Enabled"

    filter {}

    noncurrent_version_expiration {
      noncurrent_days = 30
    }
  }
}

# Bucket policy: Enforce TLS (HTTPS) only
resource "aws_s3_bucket_policy" "lakehouse_tls_only" {
  bucket = aws_s3_bucket.lakehouse.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"
        Resource = [
          aws_s3_bucket.lakehouse.arn,
          "${aws_s3_bucket.lakehouse.arn}/*"
        ]
        Condition = {
          Bool = {
            "aws:SecureTransport" = "false"
          }
        }
      }
    ]
  })

  depends_on = [aws_s3_bucket_public_access_block.lakehouse]
}

# Provision prefix placeholder markers for structured lakehouse layout
resource "aws_s3_object" "prefix_markers" {
  for_each = toset(local.prefixes)

  bucket       = aws_s3_bucket.lakehouse.id
  key          = each.value
  content_type = "application/x-directory"

  tags = {
    Type = "PrefixMarker"
  }
}
