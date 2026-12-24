locals {
  log_group_name = "/aws/lambda/${var.function_name}"

  common_tags = merge(var.tags, {
    Project     = var.project_name
    Environment = var.environment
    ManagedBy   = "Terraform"
    Purpose     = "InventoryMonitoring"
  })

  alarms = {
    errors = {
      metric_name = "Errors"
      statistic   = "Sum"
      threshold   = var.error_threshold
      description = "Lambda inventory execution errors."
    }

    duration = {
      metric_name = "Duration"
      statistic   = "Maximum"
      threshold   = var.duration_threshold_ms
      description = "Lambda execution approaching its timeout."
    }

    throttles = {
      metric_name = "Throttles"
      statistic   = "Sum"
      threshold   = var.throttle_threshold
      description = "Lambda invocation throttling detected."
    }
  }
}

# --------------------------------------------------
# Dedicated CloudWatch log group
# --------------------------------------------------

resource "aws_cloudwatch_log_group" "inventory" {
  name              = local.log_group_name
  retention_in_days = var.log_retention_days

  tags = merge(local.common_tags, {
    Name = local.log_group_name
  })
}

# --------------------------------------------------
# Lambda metric alarms
# --------------------------------------------------

resource "aws_cloudwatch_metric_alarm" "inventory" {
  for_each = local.alarms

  alarm_name        = "${var.function_name}-${each.key}"
  alarm_description = each.value.description

  namespace   = "AWS/Lambda"
  metric_name = each.value.metric_name
  statistic   = each.value.statistic

  comparison_operator = "GreaterThanOrEqualToThreshold"

  threshold           = each.value.threshold
  period              = 60
  evaluation_periods  = 1
  datapoints_to_alarm = 1

  treat_missing_data = "notBreaching"

  dimensions = {
    FunctionName = var.function_name
  }

  alarm_actions   = var.alarm_actions
  actions_enabled = length(var.alarm_actions) > 0

  tags = merge(local.common_tags, {
    Name = "${var.function_name}-${each.key}"
  })
}