variable "aws_region" {
  description = "AWS region for Terraform state storage."
  type        = string
  default     = "us-east-1"
}

variable "expected_account_id" {
  description = "Authorized AWS lab account ID."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_account_id))
    error_message = "AWS account ID must contain exactly 12 digits."
  }
}

variable "state_bucket_prefix" {
  description = "Prefix for the globally unique state bucket name."
  type        = string
  default     = "blackarrow-inventory-tfstate-"
}