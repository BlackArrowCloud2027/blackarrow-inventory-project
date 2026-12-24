locals {
  function_name = "${var.project_name}-${var.environment}"
}

resource "aws_lambda_function" "inventory" {
  function_name = local.function_name

  description = "Black Arrow AWS resource inventory, governance and FinOps automation."

  role = var.execution_role_arn

  package_type = "Zip"
  runtime      = "python3.13"
  handler      = "src.lambda_handler.lambda_handler"

  architectures = ["x86_64"]

  filename         = var.deployment_package_path
  source_code_hash = filebase64sha256(var.deployment_package_path)

  memory_size = var.memory_size
  timeout     = var.timeout

  publish = false

  ephemeral_storage {
    size = var.ephemeral_storage_size
  }

  environment {
    variables = {
      REPORT_BUCKET           = var.report_bucket_name
      REPORT_PREFIX           = var.report_prefix
      LAMBDA_REPORT_DIRECTORY = "/tmp/blackarrow-reports"
      MULTI_REGION_ENABLED    = tostring(var.multi_region_enabled)
      AWS_INCLUDED_REGIONS    = join(",", var.included_regions)
      AWS_EXCLUDED_REGIONS    = join(",", var.excluded_regions)
    }
  }

  logging_config {
    log_format = "Text"
    log_group  = var.log_group_name
  }

  tags = merge(var.tags, {
    Name        = local.function_name
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Purpose     = "InventoryAndFinOpsAutomation"
  })
}