# =============================================================================
# EventBridge Scheduler Outputs
# =============================================================================

output "schedule_name" {
  description = "Name of the inventory schedule."
  value       = aws_scheduler_schedule.inventory.name
}

output "schedule_arn" {
  description = "ARN of the inventory schedule."
  value       = aws_scheduler_schedule.inventory.arn
}

output "schedule_group_name" {
  description = "Name of the inventory schedule group."
  value       = aws_scheduler_schedule_group.inventory.name
}

output "schedule_group_arn" {
  description = "ARN of the inventory schedule group."
  value       = aws_scheduler_schedule_group.inventory.arn
}

output "schedule_state" {
  description = "Current configured state of the inventory schedule."
  value       = aws_scheduler_schedule.inventory.state
}

output "schedule_expression" {
  description = "Configured inventory schedule expression."
  value       = var.schedule_expression
}

output "schedule_timezone" {
  description = "Time zone used for scheduled execution."
  value       = var.schedule_timezone
}

# =============================================================================
# IAM Outputs
# =============================================================================

output "scheduler_role_name" {
  description = "Name of the Scheduler execution role."
  value       = aws_iam_role.scheduler.name
}

output "scheduler_role_arn" {
  description = "ARN of the Scheduler execution role."
  value       = aws_iam_role.scheduler.arn
}

output "lambda_failure_policy_name" {
  description = "Name of the Lambda failure destination policy."
  value       = aws_iam_role_policy.lambda_failure_destination.name
}

# =============================================================================
# SQS Failure Queue Outputs
# =============================================================================

output "scheduler_dlq_name" {
  description = "Name of the Scheduler delivery failure queue."
  value       = aws_sqs_queue.scheduler_dlq.name
}

output "scheduler_dlq_arn" {
  description = "ARN of the Scheduler delivery failure queue."
  value       = aws_sqs_queue.scheduler_dlq.arn
}

output "scheduler_dlq_url" {
  description = "URL of the Scheduler delivery failure queue."
  value       = aws_sqs_queue.scheduler_dlq.url
}

output "lambda_failure_queue_name" {
  description = "Name of the Lambda execution failure queue."
  value       = aws_sqs_queue.lambda_failure.name
}

output "lambda_failure_queue_arn" {
  description = "ARN of the Lambda execution failure queue."
  value       = aws_sqs_queue.lambda_failure.arn
}

output "lambda_failure_queue_url" {
  description = "URL of the Lambda execution failure queue."
  value       = aws_sqs_queue.lambda_failure.url
}

# =============================================================================
# Operational Configuration Outputs
# =============================================================================

output "scheduler_configuration" {
  description = "Configured Scheduler operational settings."

  value = {
    schedule_enabled          = var.schedule_enabled
    schedule_expression       = var.schedule_expression
    schedule_timezone         = var.schedule_timezone
    maximum_retry_attempts    = var.maximum_retry_attempts
    maximum_event_age_seconds = var.maximum_event_age_seconds
    flexible_time_window      = "OFF"
    target_lambda_arn         = var.lambda_function_arn
  }
}

output "lambda_async_configuration" {
  description = "Configured Lambda asynchronous execution settings."

  value = {
    maximum_retry_attempts    = var.lambda_maximum_retry_attempts
    maximum_event_age_seconds = var.lambda_maximum_event_age_seconds
    failure_destination_arn   = aws_sqs_queue.lambda_failure.arn
    execution_role_name       = var.lambda_execution_role_name
  }
}

output "failure_queue_configuration" {
  description = "Configured failure queue settings."

  value = {
    queue_type                = "Standard"
    encryption                = "SSE-SQS"
    message_retention_seconds = var.dlq_message_retention_seconds
    visibility_timeout        = 30
    receive_wait_time         = 20
  }
}
