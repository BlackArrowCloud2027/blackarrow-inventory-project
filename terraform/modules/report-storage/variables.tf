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

variable "report_retention_days" {
  description = "Number of days current reports are retained."
  type        = number
  default     = 90

  validation {
    condition = (
      var.report_retention_days >= 1 &&
      floor(var.report_retention_days) == var.report_retention_days
    )
    error_message = "Report retention must be a positive whole number."
  }
}

variable "noncurrent_retention_days" {
  description = "Number of days noncurrent object versions are retained."
  type        = number
  default     = 30

  validation {
    condition = (
      var.noncurrent_retention_days >= 1 &&
      floor(var.noncurrent_retention_days) == var.noncurrent_retention_days
    )
    error_message = "Noncurrent retention must be a positive whole number."
  }
}

variable "multipart_cleanup_days" {
  description = "Days before incomplete multipart uploads are aborted."
  type        = number
  default     = 7

  validation {
    condition = (
      var.multipart_cleanup_days >= 1 &&
      floor(var.multipart_cleanup_days) == var.multipart_cleanup_days
    )
    error_message = "Multipart cleanup must be a positive whole number."
  }
}

variable "tags" {
  description = "Additional resource tags."
  type        = map(string)
  default     = {}
}