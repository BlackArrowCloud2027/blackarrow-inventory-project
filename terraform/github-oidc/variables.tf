variable "expected_account_id" {
  description = "Independently verified authorized AWS lab account ID."
  type        = string
  nullable    = false
  sensitive   = true

  validation {
    condition     = can(regex("^[0-9]{12}$", var.expected_account_id))
    error_message = "Supply the authorized 12-digit AWS lab account ID."
  }
}
