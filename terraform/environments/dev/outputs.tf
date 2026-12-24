output "environment" {
  description = "Deployment environment."
  value       = var.environment
}

output "aws_region" {
  description = "Primary AWS deployment region."
  value       = var.aws_region
}

# --------------------------------------------------
# Lambda outputs
# --------------------------------------------------

output "lambda_function_name" {
  description = "Inventory Lambda function name."
  value       = module.lambda.function_name
}

output "lambda_function_arn" {
  description = "Inventory Lambda function ARN."
  value       = module.lambda.function_arn
}

output "lambda_runtime" {
  description = "Lambda runtime."
  value       = module.lambda.runtime
}

output "lambda_memory_size" {
  description = "Lambda memory allocation in MB."
  value       = module.lambda.memory_size
}

output "lambda_timeout" {
  description = "Lambda timeout in seconds."
  value       = module.lambda.timeout
}

output "deployment_package_hash" {
  description = "Base64-encoded deployment package SHA-256."
  value       = module.lambda.deployment_package_hash
}

# --------------------------------------------------
# S3 outputs
# --------------------------------------------------

output "report_bucket_name" {
  description = "Inventory report storage bucket."
  value       = module.report_storage.bucket_name
}

output "report_bucket_arn" {
  description = "Inventory report storage bucket ARN."
  value       = module.report_storage.bucket_arn
}

output "report_prefix" {
  description = "Report object prefix."
  value       = module.report_storage.report_prefix
}

# --------------------------------------------------
# IAM outputs
# --------------------------------------------------

output "lambda_execution_role_name" {
  description = "Lambda execution role name."
  value       = module.iam.role_name
}

output "lambda_execution_role_arn" {
  description = "Lambda execution role ARN."
  value       = module.iam.role_arn
}

# --------------------------------------------------
# Monitoring outputs
# --------------------------------------------------

output "cloudwatch_log_group_name" {
  description = "Lambda CloudWatch log group."
  value       = module.monitoring.log_group_name
}

output "cloudwatch_alarm_names" {
  description = "Inventory CloudWatch alarm names."
  value       = module.monitoring.alarm_names
}

output "cloudwatch_alarm_arns" {
  description = "Inventory CloudWatch alarm ARNs."
  value       = module.monitoring.alarm_arns
}

output "duration_alarm_threshold_ms" {
  description = "Duration alarm threshold in milliseconds."
  value       = local.duration_threshold_ms
}

# --------------------------------------------------
# Inventory configuration
# --------------------------------------------------

output "inventory_configuration" {
  description = "Configured inventory discovery scope."

  value = {
    multi_region_enabled  = var.multi_region_enabled
    included_regions      = var.included_regions
    excluded_regions      = var.excluded_regions
    report_retention_days = var.report_retention_days
  }
}