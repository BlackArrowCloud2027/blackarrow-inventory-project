
# Phase 15.11: Restricted Terraform planning permissions.

variable "plan_state_bucket_name" {
  description = "Existing Terraform state bucket."
  type        = string
  sensitive   = true
  nullable    = false

  validation {
    condition = can(regex(
      "^blackarrow-inventory-tfstate-[a-z0-9-]+$",
      var.plan_state_bucket_name
    ))
    error_message = "An authorized Black Arrow state bucket is required."
  }
}

variable "plan_report_bucket_name" {
  description = "Exact deployed development report bucket."
  type        = string
  sensitive   = true
  nullable    = false

  validation {
    condition = can(regex(
      "^blackarrow-inventory-reports-dev-[a-z0-9-]+$",
      var.plan_report_bucket_name
    ))
    error_message = "An authorized Black Arrow report bucket is required."
  }
}

locals {
  plan_account_id = var.expected_account_id
  plan_region     = "us-east-1"
  plan_name       = "blackarrow-inventory-dev"

  plan_state_bucket_arn  = "arn:aws:s3:::${var.plan_state_bucket_name}"
  plan_report_bucket_arn = "arn:aws:s3:::${var.plan_report_bucket_name}"

  plan_state_arn = "${local.plan_state_bucket_arn}/inventory/dev/terraform.tfstate"
  plan_lock_arn  = "${local.plan_state_arn}.tflock"

  plan_lambda_arn = "arn:aws:lambda:${local.plan_region}:${local.plan_account_id}:function:${local.plan_name}"

  plan_application_role_arns = [
    "arn:aws:iam::${local.plan_account_id}:role/${local.plan_name}-lambda-role",
    "arn:aws:iam::${local.plan_account_id}:role/${local.plan_name}-scheduler-role"
  ]

  plan_alarm_arns = [
    for alarm in ["duration", "errors", "throttles"] :
    "arn:aws:cloudwatch:${local.plan_region}:${local.plan_account_id}:alarm:${local.plan_name}-${alarm}"
  ]

  plan_log_group_arn = "arn:aws:logs:${local.plan_region}:${local.plan_account_id}:log-group:/aws/lambda/${local.plan_name}"

  plan_schedule_group_arn = "arn:aws:scheduler:${local.plan_region}:${local.plan_account_id}:schedule-group/${local.plan_name}"
  plan_schedule_arn       = "arn:aws:scheduler:${local.plan_region}:${local.plan_account_id}:schedule/${local.plan_name}/${local.plan_name}-daily"

  plan_queue_arns = [
    for queue in ["scheduler-dlq", "lambda-failure"] :
    "arn:aws:sqs:${local.plan_region}:${local.plan_account_id}:${local.plan_name}-${queue}"
  ]
}

data "aws_iam_policy_document" "terraform_plan" {

  statement {
    sid    = "ListApplicationStatePrefix"
    effect = "Allow"

    actions = ["s3:ListBucket"]

    resources = [local.plan_state_bucket_arn]

    condition {
      test     = "StringLike"
      variable = "s3:prefix"

      values = [
        "inventory/dev/*",
        "env:/"
      ]
    }
  }

  statement {
    sid    = "ReadApplicationState"
    effect = "Allow"

    actions   = ["s3:GetObject"]
    resources = [local.plan_state_arn]
  }

  statement {
    sid    = "ManageApplicationStateLock"
    effect = "Allow"

    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject"
    ]

    resources = [local.plan_lock_arn]
  }

  statement {
    sid    = "DenyApplicationStateModification"
    effect = "Deny"

    actions = [
      "s3:PutObject",
      "s3:DeleteObject",
      "s3:DeleteObjectVersion"
    ]

    resources = [local.plan_state_arn]
  }

  statement {
    sid    = "DenyIdentityAdministrationState"
    effect = "Deny"

    actions = ["s3:*"]

    resources = [
      "${local.plan_state_bucket_arn}/security/github-oidc/*"
    ]
  }

  statement {
    sid    = "InspectApplicationIAMRoles"
    effect = "Allow"

    actions = [
      "iam:GetRole",
      "iam:GetRolePolicy",
      "iam:ListRolePolicies",
      "iam:ListAttachedRolePolicies",
      "iam:ListRoleTags"
    ]

    resources = local.plan_application_role_arns
  }

  statement {
    sid    = "InspectInventoryLambda"
    effect = "Allow"

    actions = [
      "lambda:GetFunction",
      "lambda:GetFunctionConfiguration",
      "lambda:GetFunctionConcurrency",
      "lambda:GetFunctionCodeSigningConfig",
      "lambda:GetFunctionEventInvokeConfig",
      "lambda:GetRuntimeManagementConfig",
      "lambda:ListVersionsByFunction",
      "lambda:ListTags"
    ]

    resources = [local.plan_lambda_arn]
  }

  statement {
    sid    = "InspectReportBucket"
    effect = "Allow"

    actions = [
      "s3:ListBucket",
      "s3:GetBucketLocation",
      "s3:GetBucketAcl",
      "s3:GetBucketPolicy",
      "s3:GetBucketPolicyStatus",
      "s3:GetBucketPublicAccessBlock",
      "s3:GetBucketOwnershipControls",
      "s3:GetBucketVersioning",
      "s3:GetBucketTagging",
      "s3:GetEncryptionConfiguration",
      "s3:GetLifecycleConfiguration",
      "s3:GetBucketObjectLockConfiguration",
      "s3:GetBucketLogging",
      "s3:GetBucketWebsite",
      "s3:GetBucketCORS",
      "s3:GetBucketRequestPayment",
      "s3:GetAccelerateConfiguration",
      "s3:GetReplicationConfiguration"
    ]

    resources = [local.plan_report_bucket_arn]
  }

  statement {
    sid    = "InspectInventoryAlarms"
    effect = "Allow"

    actions = [
      "cloudwatch:DescribeAlarms",
      "cloudwatch:ListTagsForResource"
    ]

    resources = local.plan_alarm_arns
  }

  statement {
    sid    = "DiscoverLogGroupMetadata"
    effect = "Allow"

    actions   = ["logs:DescribeLogGroups"]
    resources = ["*"]

    condition {
      test     = "StringEquals"
      variable = "aws:RequestedRegion"
      values   = [local.plan_region]
    }
  }

  statement {
    sid    = "InspectInventoryLogGroupTags"
    effect = "Allow"

    actions = [
      "logs:ListTagsForResource",
      "logs:ListTagsLogGroup"
    ]

    resources = [
      local.plan_log_group_arn,
      "${local.plan_log_group_arn}:*"
    ]
  }

  statement {
    sid    = "InspectInventorySchedule"
    effect = "Allow"

    actions   = ["scheduler:GetSchedule"]
    resources = [local.plan_schedule_arn]
  }

  statement {
    sid    = "InspectInventoryScheduleGroup"
    effect = "Allow"

    actions = [
      "scheduler:GetScheduleGroup",
      "scheduler:ListTagsForResource"
    ]

    resources = [local.plan_schedule_group_arn]
  }

  statement {
    sid    = "InspectInventoryFailureQueues"
    effect = "Allow"

    actions = [
      "sqs:GetQueueAttributes",
      "sqs:GetQueueUrl",
      "sqs:ListQueueTags"
    ]

    resources = local.plan_queue_arns
  }
}

resource "aws_iam_role_policy" "terraform_plan" {
  name   = "blackarrow-terraform-plan-policy"
  role   = aws_iam_role.github["plan"].name
  policy = data.aws_iam_policy_document.terraform_plan.json
}
