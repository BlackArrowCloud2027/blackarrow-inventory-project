output "role_arns" {
  description = "Authentication-only role ARNs for locally reviewed GitHub environment configuration."
  value       = { for key, role in aws_iam_role.github : key => role.arn }
  sensitive   = true
}
