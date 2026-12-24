locals {
  bucket_prefix = "${var.project_name}-reports-${var.environment}-"
  report_prefix = "inventory"
}

# --------------------------------------------------
# S3 report storage bucket
# --------------------------------------------------

resource "aws_s3_bucket" "reports" {
  bucket_prefix = local.bucket_prefix
  force_destroy = false

  tags = merge(var.tags, {
    Name        = "${var.project_name}-reports-${var.environment}"
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Purpose     = "InventoryReportStorage"
  })
}

# --------------------------------------------------
# Object ownership
# --------------------------------------------------

resource "aws_s3_bucket_ownership_controls" "reports" {
  bucket = aws_s3_bucket.reports.id

  rule {
    object_ownership = "BucketOwnerEnforced"
  }
}

# --------------------------------------------------
# Public access protection
# --------------------------------------------------

resource "aws_s3_bucket_public_access_block" "reports" {
  bucket = aws_s3_bucket.reports.id

  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

# --------------------------------------------------
# Server-side encryption
# --------------------------------------------------

resource "aws_s3_bucket_server_side_encryption_configuration" "reports" {
  bucket = aws_s3_bucket.reports.id

  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

# --------------------------------------------------
# Bucket versioning
# --------------------------------------------------

resource "aws_s3_bucket_versioning" "reports" {
  bucket = aws_s3_bucket.reports.id

  versioning_configuration {
    status = "Enabled"
  }
}

# --------------------------------------------------
# HTTPS-only bucket policy
# --------------------------------------------------

resource "aws_s3_bucket_policy" "reports" {
  bucket = aws_s3_bucket.reports.id

  depends_on = [
    aws_s3_bucket_public_access_block.reports
  ]

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = "*"
        Action    = "s3:*"

        Resource = [
          aws_s3_bucket.reports.arn,
          "${aws_s3_bucket.reports.arn}/*"
        ]

        Condition = {
          Bool = {
            "aws:SecureTransport" = "false"
          }
        }
      }
    ]
  })
}

# --------------------------------------------------
# Report lifecycle management
# --------------------------------------------------

resource "aws_s3_bucket_lifecycle_configuration" "reports" {
  bucket = aws_s3_bucket.reports.id

  depends_on = [
    aws_s3_bucket_versioning.reports
  ]

  rule {
    id     = "inventory-report-retention"
    status = "Enabled"

    filter {
      prefix = "${local.report_prefix}/"
    }

    expiration {
      days = var.report_retention_days
    }

    noncurrent_version_expiration {
      noncurrent_days = var.noncurrent_retention_days
    }

    abort_incomplete_multipart_upload {
      days_after_initiation = var.multipart_cleanup_days
    }
  }

  rule {
    id     = "remove-expired-delete-markers"
    status = "Enabled"

    filter {
      prefix = "${local.report_prefix}/"
    }

    expiration {
      expired_object_delete_marker = true
    }
  }
}