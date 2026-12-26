# =============================================================================
# EventBridge Scheduler - Failure Handling Infrastructure
# =============================================================================

resource "aws_sqs_queue" "scheduler_dlq" {
  name = "${var.name_prefix}-scheduler-dlq"

  fifo_queue                = false
  sqs_managed_sse_enabled   = true
  message_retention_seconds = var.dlq_message_retention_seconds

  visibility_timeout_seconds = 30
  receive_wait_time_seconds  = 20

  tags = merge(var.tags, {
    Name    = "${var.name_prefix}-scheduler-dlq"
    Purpose = "SchedulerDeliveryFailures"
  })
}

resource "aws_sqs_queue" "lambda_failure" {
  name = "${var.name_prefix}-lambda-failure"

  fifo_queue                = false
  sqs_managed_sse_enabled   = true
  message_retention_seconds = var.dlq_message_retention_seconds

  visibility_timeout_seconds = 30
  receive_wait_time_seconds  = 20

  tags = merge(var.tags, {
    Name    = "${var.name_prefix}-lambda-failure"
    Purpose = "LambdaExecutionFailures"
  })
}

# =============================================================================
# Queue Security Policies
# =============================================================================

resource "aws_sqs_queue_policy" "scheduler_dlq" {
  queue_url = aws_sqs_queue.scheduler_dlq.id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = "*"
        Action    = "sqs:*"
        Resource  = aws_sqs_queue.scheduler_dlq.arn

        Condition = {
          Bool = {
            "aws:SecureTransport" = "false"
          }
        }
      }
    ]
  })
}

resource "aws_sqs_queue_policy" "lambda_failure" {
  queue_url = aws_sqs_queue.lambda_failure.id

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid       = "DenyInsecureTransport"
        Effect    = "Deny"
        Principal = "*"
        Action    = "sqs:*"
        Resource  = aws_sqs_queue.lambda_failure.arn

        Condition = {
          Bool = {
            "aws:SecureTransport" = "false"
          }
        }
      }
    ]
  })
}
# =============================================================================
# Scheduler Identity and Schedule Group
# =============================================================================

data "aws_caller_identity" "current" {}

resource "aws_scheduler_schedule_group" "inventory" {
  name = var.name_prefix

  tags = merge(var.tags, {
    Name    = var.name_prefix
    Purpose = "InventoryScheduling"
  })
}

# =============================================================================
# Scheduler Execution Role
# =============================================================================

resource "aws_iam_role" "scheduler" {
  name = "${var.name_prefix}-scheduler-role"

  description = "Least-privilege execution role for inventory scheduling."

  assume_role_policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid    = "AllowSchedulerAssumeRole"
        Effect = "Allow"

        Principal = {
          Service = "scheduler.amazonaws.com"
        }

        Action = "sts:AssumeRole"

        Condition = {
          StringEquals = {
            "aws:SourceAccount" = data.aws_caller_identity.current.account_id
          }

          ArnEquals = {
            "aws:SourceArn" = aws_scheduler_schedule_group.inventory.arn
          }
        }
      }
    ]
  })

  tags = merge(var.tags, {
    Name    = "${var.name_prefix}-scheduler-role"
    Purpose = "SchedulerExecution"
  })
}

# =============================================================================
# Scheduler Invocation and Failure Delivery Permissions
# =============================================================================

resource "aws_iam_role_policy" "scheduler" {
  name = "${var.name_prefix}-scheduler-policy"
  role = aws_iam_role.scheduler.name

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid      = "InvokeInventoryLambda"
        Effect   = "Allow"
        Action   = "lambda:InvokeFunction"
        Resource = var.lambda_function_arn
      },
      {
        Sid      = "PublishSchedulerDeliveryFailure"
        Effect   = "Allow"
        Action   = "sqs:SendMessage"
        Resource = aws_sqs_queue.scheduler_dlq.arn
      }
    ]
  })
}
# =============================================================================
# EventBridge Inventory Schedule
# =============================================================================

resource "aws_scheduler_schedule" "inventory" {
  name        = "${var.name_prefix}-daily"
  group_name  = aws_scheduler_schedule_group.inventory.name
  description = "Scheduled multi-region AWS inventory and governance reporting."

  schedule_expression          = var.schedule_expression
  schedule_expression_timezone = var.schedule_timezone

  state = var.schedule_enabled ? "ENABLED" : "DISABLED"

  flexible_time_window {
    mode = "OFF"
  }

  target {
    arn      = var.lambda_function_arn
    role_arn = aws_iam_role.scheduler.arn

    input = <<-JSON
      {
        "source": "blackarrow.scheduler",
        "trigger": "scheduled",
        "schedule_arn": "<aws.scheduler.schedule-arn>",
        "scheduled_time": "<aws.scheduler.scheduled-time>",
        "execution_id": "<aws.scheduler.execution-id>",
        "attempt_number": "<aws.scheduler.attempt-number>"
      }
    JSON

    retry_policy {
      maximum_retry_attempts       = var.maximum_retry_attempts
      maximum_event_age_in_seconds = var.maximum_event_age_seconds
    }

    dead_letter_config {
      arn = aws_sqs_queue.scheduler_dlq.arn
    }
  }

  depends_on = [
    aws_iam_role_policy.scheduler,
    aws_sqs_queue_policy.scheduler_dlq,
    aws_lambda_function_event_invoke_config.inventory
  ]

}
# =============================================================================
# Lambda Failure Destination Permissions
# =============================================================================

resource "aws_iam_role_policy" "lambda_failure_destination" {
  name = "${var.name_prefix}-lambda-failure-policy"
  role = var.lambda_execution_role_name

  policy = jsonencode({
    Version = "2012-10-17"

    Statement = [
      {
        Sid      = "PublishLambdaExecutionFailure"
        Effect   = "Allow"
        Action   = "sqs:SendMessage"
        Resource = aws_sqs_queue.lambda_failure.arn
      }
    ]
  })
}

# =============================================================================
# Lambda Asynchronous Invocation Configuration
# =============================================================================

resource "aws_lambda_function_event_invoke_config" "inventory" {
  function_name = var.lambda_function_arn

  maximum_retry_attempts       = var.lambda_maximum_retry_attempts
  maximum_event_age_in_seconds = var.lambda_maximum_event_age_seconds

  destination_config {
    on_failure {
      destination = aws_sqs_queue.lambda_failure.arn
    }
  }

  depends_on = [
    aws_iam_role_policy.lambda_failure_destination,
    aws_sqs_queue_policy.lambda_failure
  ]
}
