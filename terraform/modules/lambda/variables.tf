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

variable "execution_role_arn" {
  description = "ARN of the Lambda execution role."
  type        = string
}

variable "deployment_package_path" {
  description = "Path to the Lambda ZIP deployment package."
  type        = string
}

variable "report_bucket_name" {
  description = "Name of the S3 report storage bucket."
  type        = string
}

variable "report_prefix" {
  description = "S3 prefix for inventory reports."
  type        = string
  default     = "inventory"
}

variable "log_group_name" {
  description = "Name of the dedicated CloudWatch log group."
  type        = string
}

variable "memory_size" {
  description = "Lambda memory allocation in MB."
  type        = number
  default     = 512

  validation {
    condition = (
      var.memory_size >= 128 &&
      var.memory_size <= 10240 &&
      floor(var.memory_size) == var.memory_size
    )
    error_message = "Memory must be a whole number between 128 and 10240 MB."
  }
}

variable "timeout" {
  description = "Lambda execution timeout in seconds."
  type        = number
  default     = 300

  validation {
    condition = (
      var.timeout >= 1 &&
      var.timeout <= 900 &&
      floor(var.timeout) == var.timeout
    )
    error_message = "Timeout must be a whole number between 1 and 900 seconds."
  }
}

variable "ephemeral_storage_size" {
  description = "Lambda temporary storage in MB."
  type        = number
  default     = 512

  validation {
    condition = (
      var.ephemeral_storage_size >= 512 &&
      var.ephemeral_storage_size <= 10240 &&
      floor(var.ephemeral_storage_size) == var.ephemeral_storage_size
    )
    error_message = "Ephemeral storage must be between 512 and 10240 MB."
  }
}

variable "multi_region_enabled" {
  description = "Enable multi-region inventory discovery."
  type        = bool
  default     = true
}

variable "included_regions" {
  description = "AWS regions included in inventory discovery."
  type        = list(string)

  default = [
    "us-east-1",
    "us-east-2",
    "us-west-2"
  ]
}

variable "excluded_regions" {
  description = "AWS regions excluded from inventory discovery."
  type        = list(string)
  default     = []
}

variable "tags" {
  description = "Additional resource tags."
  type        = map(string)
  default     = {}
}