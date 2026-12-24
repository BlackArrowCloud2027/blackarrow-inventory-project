variable "project_name" {
  description = "Name of the project."
  type        = string
  default     = "blackarrow-inventory"
}

variable "environment" {
  description = "Deployment environment."
  type        = string
  default     = "dev"
}

variable "function_name" {
  description = "Name of the Lambda function being monitored."
  type        = string
}

variable "log_retention_days" {
  description = "CloudWatch log retention period."
  type        = number
  default     = 30

  validation {
    condition = contains([
      1, 3, 5, 7, 14, 30, 60, 90,
      120, 150, 180, 365, 400, 545,
      731, 1096, 1827, 2192, 2557,
      2922, 3288, 3653
    ], var.log_retention_days)

    error_message = "Provide a supported CloudWatch log retention period."
  }
}

variable "error_threshold" {
  description = "Lambda error count alarm threshold."
  type        = number
  default     = 1

  validation {
    condition     = var.error_threshold >= 1
    error_message = "Error threshold must be at least 1."
  }
}

variable "duration_threshold_ms" {
  description = "Lambda duration alarm threshold in milliseconds."
  type        = number
  default     = 240000

  validation {
    condition     = var.duration_threshold_ms > 0
    error_message = "Duration threshold must be positive."
  }
}

variable "throttle_threshold" {
  description = "Lambda throttling alarm threshold."
  type        = number
  default     = 1

  validation {
    condition     = var.throttle_threshold >= 1
    error_message = "Throttle threshold must be at least 1."
  }
}

variable "alarm_actions" {
  description = "Optional SNS topic ARNs for alarm notifications."
  type        = list(string)
  default     = []
}

variable "tags" {
  description = "Additional resource tags."
  type        = map(string)
  default     = {}
}