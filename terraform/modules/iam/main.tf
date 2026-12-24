locals {
  role_name = "${var.project_name}-${var.environment}-lambda-role"

  log_stream_arn = "${trimsuffix(var.log_group_arn, ":*")}:log-stream:*"
}

# --------------------------------------------------
# Lambda trust policy
# --------------------------------------------------

data "aws_iam_policy_document" "lambda_assume_role" {
  statement {
    sid     = "AllowLambdaAssumeRole"
    effect  = "Allow"
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

# --------------------------------------------------
# Lambda execution role
# --------------------------------------------------

resource "aws_iam_role" "lambda_execution" {
  name               = local.role_name
  assume_role_policy = data.aws_iam_policy_document.lambda_assume_role.json

  tags = merge(var.tags, {
    Name        = local.role_name
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Purpose     = "InventoryLambdaExecution"
  })
}

# --------------------------------------------------
# Read-only inventory discovery policy
# --------------------------------------------------

data "aws_iam_policy_document" "inventory_discovery" {
  statement {
    sid    = "EC2AndEBSDiscovery"
    effect = "Allow"

    actions = [
      "ec2:DescribeInstances",
      "ec2:DescribeVolumes",
      "ec2:DescribeRegions"
    ]

    resources = ["*"]
  }

  statement {
    sid    = "RDSDiscovery"
    effect = "Allow"

    actions = [
      "rds:DescribeDBInstances",
      "rds:ListTagsForResource"
    ]

    resources = ["*"]
  }

  statement {
    sid    = "S3BucketDiscovery"
    effect = "Allow"

    actions = [
      "s3:ListAllMyBuckets"
    ]

    resources = ["*"]
  }

  statement {
    sid    = "S3BucketConfigurationDiscovery"
    effect = "Allow"

    actions = [
      "s3:GetBucketLocation",
      "s3:GetBucketTagging",
      "s3:GetEncryptionConfiguration",
      "s3:GetBucketPublicAccessBlock",
      "s3:GetBucketPolicyStatus",
      "s3:GetBucketVersioning",
      "s3:GetLifecycleConfiguration",
      "s3:GetBucketLogging"
    ]

    resources = ["arn:aws:s3:::*"]
  }
}

resource "aws_iam_role_policy" "inventory_discovery" {
  name   = "inventory-discovery"
  role   = aws_iam_role.lambda_execution.name
  policy = data.aws_iam_policy_document.inventory_discovery.json
}

# --------------------------------------------------
# Scoped S3 report publication policy
# --------------------------------------------------

data "aws_iam_policy_document" "report_publication" {
  statement {
    sid    = "PublishInventoryReports"
    effect = "Allow"

    actions = [
      "s3:PutObject"
    ]

    resources = [
      var.report_objects_arn
    ]
  }
}

resource "aws_iam_role_policy" "report_publication" {
  name   = "report-publication"
  role   = aws_iam_role.lambda_execution.name
  policy = data.aws_iam_policy_document.report_publication.json
}

# --------------------------------------------------
# Scoped CloudWatch logging policy
# --------------------------------------------------

data "aws_iam_policy_document" "cloudwatch_logging" {
  statement {
    sid    = "WriteLambdaExecutionLogs"
    effect = "Allow"

    actions = [
      "logs:CreateLogStream",
      "logs:PutLogEvents"
    ]

    resources = [
      local.log_stream_arn
    ]
  }
}

resource "aws_iam_role_policy" "cloudwatch_logging" {
  name   = "cloudwatch-logging"
  role   = aws_iam_role.lambda_execution.name
  policy = data.aws_iam_policy_document.cloudwatch_logging.json
}