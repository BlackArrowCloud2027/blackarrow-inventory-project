output "role_arn" {
  description = "ARN of the Lambda execution role."
  value       = aws_iam_role.lambda_execution.arn

  depends_on = [
    aws_iam_role_policy.inventory_discovery,
    aws_iam_role_policy.report_publication,
    aws_iam_role_policy.cloudwatch_logging
  ]
}

output "role_name" {
  description = "Name of the Lambda execution role."
  value       = aws_iam_role.lambda_execution.name
}

output "role_unique_id" {
  description = "Unique identifier of the Lambda execution role."
  value       = aws_iam_role.lambda_execution.unique_id
}

output "discovery_policy_name" {
  description = "Name of the inventory discovery policy."
  value       = aws_iam_role_policy.inventory_discovery.name
}

output "publication_policy_name" {
  description = "Name of the report publication policy."
  value       = aws_iam_role_policy.report_publication.name
}

output "logging_policy_name" {
  description = "Name of the CloudWatch logging policy."
  value       = aws_iam_role_policy.cloudwatch_logging.name
}