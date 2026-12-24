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

variable "report_objects_arn" {
  description = "Scoped S3 object ARN for report publication."
  type        = string

  validation {
    condition = can(regex(
      "^arn:aws:s3:::[^/]+/inventory/\\*$",
      var.report_objects_arn
    ))
    error_message = "Provide an S3 ARN scoped to the inventory/* prefix."
  }
}

variable "log_group_arn" {
  description = "ARN of the dedicated Lambda CloudWatch log group."
  type        = string
}

variable "tags" {
  description = "Additional resource tags."
  type        = map(string)
  default     = {}
}