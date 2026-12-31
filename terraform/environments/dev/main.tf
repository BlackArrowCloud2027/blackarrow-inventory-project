locals {
  function_name = "${var.project_name}-${var.environment}"

  deployment_package_path = "../../../build/blackarrow-inventory.zip"


  duration_threshold_ms = var.lambda_timeout * 1000 * 0.8

  common_tags = {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Owner       = var.owner
    CostCenter  = var.cost_center
  }
}

# --------------------------------------------------
# S3 report storage
# --------------------------------------------------

module "report_storage" {
  source = "../../modules/report-storage"

  project_name = var.project_name
  environment  = var.environment

  report_retention_days     = var.report_retention_days
  noncurrent_retention_days = var.noncurrent_retention_days
  multipart_cleanup_days    = var.multipart_cleanup_days

  tags = local.common_tags
}

# --------------------------------------------------
# CloudWatch monitoring
# --------------------------------------------------

module "monitoring" {
  source = "../../modules/monitoring"

  project_name  = var.project_name
  environment   = var.environment
  function_name = local.function_name

  log_retention_days    = var.log_retention_days
  error_threshold       = var.error_threshold
  duration_threshold_ms = local.duration_threshold_ms
  throttle_threshold    = var.throttle_threshold
  alarm_actions         = var.alarm_actions

  tags = local.common_tags
}

# --------------------------------------------------
# Least-privilege IAM
# --------------------------------------------------

module "iam" {
  source = "../../modules/iam"

  project_name = var.project_name
  environment  = var.environment

  report_objects_arn = module.report_storage.report_objects_arn
  log_group_arn      = module.monitoring.log_group_arn

  tags = local.common_tags
}

# --------------------------------------------------
# Inventory Lambda function
# --------------------------------------------------

module "lambda" {
  source = "../../modules/lambda"

  project_name = var.project_name
  environment  = var.environment

  execution_role_arn      = module.iam.role_arn
  deployment_package_path = local.deployment_package_path

  report_bucket_name = module.report_storage.bucket_name
  report_prefix      = module.report_storage.report_prefix

  log_group_name = module.monitoring.log_group_name

  memory_size            = var.lambda_memory_size
  timeout                = var.lambda_timeout
  ephemeral_storage_size = var.lambda_ephemeral_storage_size

  multi_region_enabled = var.multi_region_enabled
  included_regions     = var.included_regions
  excluded_regions     = var.excluded_regions

  tags = merge(local.common_tags, {
    DeploymentValidation = "phase15-12-validation"
  })

  depends_on = [
    module.report_storage
  ]
}
# =============================================================================
# EventBridge Scheduled Inventory Automation
# =============================================================================

module "scheduler" {
  source = "../../modules/scheduler"

  name_prefix                = local.function_name
  lambda_function_arn        = module.lambda.function_arn
  lambda_execution_role_name = module.iam.role_name

  schedule_enabled    = var.scheduler_enabled
  schedule_expression = var.scheduler_expression
  schedule_timezone   = var.scheduler_timezone

  maximum_retry_attempts    = var.scheduler_maximum_retry_attempts
  maximum_event_age_seconds = var.scheduler_maximum_event_age_seconds

  lambda_maximum_retry_attempts    = var.lambda_async_maximum_retry_attempts
  lambda_maximum_event_age_seconds = var.lambda_async_maximum_event_age_seconds

  dlq_message_retention_seconds = var.failure_queue_retention_seconds

  tags = local.common_tags
}
