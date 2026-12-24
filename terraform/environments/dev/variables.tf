variable "aws_region" {
  description = "Primary AWS deployment region."
  type        = string
  default     = "us-east-1"
}

variable "expected_account_id" {
  description = "Authorized AWS lab account ID."
  type        = string

  validation {
    condition = can(regex(
      "^[0-9]{12}$",
      var.expected_account_id
    ))
    error_message = "AWS account ID must contain exactly 12 digits."
  }
}

variable "project_name" {
  description = "Project resource naming prefix."
  type        = string
  default     = "blackarrow-inventory"
}

variable "environment" {
  description = "Deployment environment."
  type        = string
  default     = "dev"

  validation {
    condition     = var.environment == "dev"
    error_message = "This root configuration is for development only."
  }
}

variable "owner" {
  description = "Resource owner tag."
  type        = string
  default     = "BlackArrowCloud"
}

variable "cost_center" {
  description = "Resource cost center tag."
  type        = string
  default     = "PersonalLab"
}

variable "lambda_memory_size" {
  description = "Lambda memory allocation in MB."
  type        = number
  default     = 512
}

variable "lambda_timeout" {
  description = "Lambda timeout in seconds."
  type        = number
  default     = 300
}

variable "lambda_ephemeral_storage_size" {
  description = "Lambda temporary storage in MB."
  type        = number
  default     = 512
}

variable "multi_region_enabled" {
  description = "Enable multi-region inventory discovery."
  type        = bool
  default     = true
}

variable "included_regions" {
  description = "Regions included in inventory discovery."
  type        = list(string)

  default = [
    "us-east-1",
    "us-east-2",
    "us-west-2"
  ]
}

variable "excluded_regions" {
  description = "Regions excluded from inventory discovery."
  type        = list(string)
  default     = []
}

variable "report_retention_days" {
  description = "Current report retention period."
  type        = number
  default     = 90
}

variable "noncurrent_retention_days" {
  description = "Noncurrent report version retention."
  type        = number
  default     = 30
}

variable "multipart_cleanup_days" {
  description = "Incomplete multipart upload retention."
  type        = number
  default     = 7
}

variable "log_retention_days" {
  description = "CloudWatch log retention period."
  type        = number
  default     = 30
}

variable "error_threshold" {
  description = "Lambda execution error alarm threshold."
  type        = number
  default     = 1
}

variable "throttle_threshold" {
  description = "Lambda throttling alarm threshold."
  type        = number
  default     = 1
}

variable "alarm_actions" {
  description = "Optional alarm notification action ARNs."
  type        = list(string)
  default     = []
}