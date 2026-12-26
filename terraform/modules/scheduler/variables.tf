variable "name_prefix" {
  description = "Naming prefix for scheduler resources."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[a-z0-9-]{3,40}$", var.name_prefix))
    error_message = "Name prefix must contain 3 to 40 lowercase letters, numbers, or hyphens."
  }
}

variable "lambda_function_arn" {
  description = "ARN of the Lambda function invoked by EventBridge Scheduler."
  type        = string
  nullable    = false
}

variable "schedule_expression" {
  description = "EventBridge Scheduler cron or rate expression."
  type        = string
  default     = "cron(0 6 * * ? *)"
  nullable    = false

  validation {
    condition = (
      can(regex("^cron\\(.+\\)$", var.schedule_expression)) ||
      can(regex("^rate\\(.+\\)$", var.schedule_expression))
    )
    error_message = "Schedule expression must use cron() or rate()."
  }
}

variable "schedule_timezone" {
  description = "IANA time zone used to evaluate the schedule."
  type        = string
  default     = "America/Chicago"
  nullable    = false
}

variable "schedule_enabled" {
  description = "Whether automatic inventory execution is enabled."
  type        = bool
  default     = false
  nullable    = false
}

variable "maximum_retry_attempts" {
  description = "Maximum number of scheduler delivery retry attempts."
  type        = number
  default     = 2
  nullable    = false

  validation {
    condition = (
      var.maximum_retry_attempts >= 0 &&
      var.maximum_retry_attempts <= 185 &&
      floor(var.maximum_retry_attempts) == var.maximum_retry_attempts
    )
    error_message = "Retry attempts must be an integer between 0 and 185."
  }
}

variable "maximum_event_age_seconds" {
  description = "Maximum age of an undelivered scheduler event."
  type        = number
  default     = 3600
  nullable    = false

  validation {
    condition = (
      var.maximum_event_age_seconds >= 60 &&
      var.maximum_event_age_seconds <= 86400 &&
      floor(var.maximum_event_age_seconds) == var.maximum_event_age_seconds
    )
    error_message = "Maximum event age must be an integer between 60 and 86400 seconds."
  }
}

variable "dlq_message_retention_seconds" {
  description = "Retention period for messages in the failure queues."
  type        = number
  default     = 1209600
  nullable    = false

  validation {
    condition = (
      var.dlq_message_retention_seconds >= 60 &&
      var.dlq_message_retention_seconds <= 1209600 &&
      floor(var.dlq_message_retention_seconds) == var.dlq_message_retention_seconds
    )
    error_message = "Message retention must be an integer between 60 and 1209600 seconds."
  }
}

variable "tags" {
  description = "Common resource tags."
  type        = map(string)
  default     = {}
  nullable    = false
}
# =============================================================================
# Lambda Asynchronous Execution Configuration
# =============================================================================

variable "lambda_execution_role_name" {
  description = "Name of the existing inventory Lambda execution role."
  type        = string
  nullable    = false
}

variable "lambda_maximum_retry_attempts" {
  description = "Maximum retries for asynchronous Lambda function errors."
  type        = number
  default     = 2
  nullable    = false

  validation {
    condition = (
      var.lambda_maximum_retry_attempts >= 0 &&
      var.lambda_maximum_retry_attempts <= 2 &&
      floor(var.lambda_maximum_retry_attempts) == var.lambda_maximum_retry_attempts
    )
    error_message = "Lambda retry attempts must be an integer between 0 and 2."
  }
}

variable "lambda_maximum_event_age_seconds" {
  description = "Maximum age of an asynchronous Lambda invocation event."
  type        = number
  default     = 3600
  nullable    = false

  validation {
    condition = (
      var.lambda_maximum_event_age_seconds >= 60 &&
      var.lambda_maximum_event_age_seconds <= 21600 &&
      floor(var.lambda_maximum_event_age_seconds) == var.lambda_maximum_event_age_seconds
    )
    error_message = "Lambda maximum event age must be an integer between 60 and 21600 seconds."
  }
}
