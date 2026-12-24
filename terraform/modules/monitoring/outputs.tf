output "log_group_name" {
  description = "Name of the Lambda CloudWatch log group."
  value       = aws_cloudwatch_log_group.inventory.name
}

output "log_group_arn" {
  description = "ARN of the Lambda CloudWatch log group."
  value       = aws_cloudwatch_log_group.inventory.arn
}

output "log_retention_days" {
  description = "CloudWatch log retention period."
  value       = aws_cloudwatch_log_group.inventory.retention_in_days
}

output "alarm_names" {
  description = "Map of CloudWatch metric alarm names."

  value = {
    for key, alarm in aws_cloudwatch_metric_alarm.inventory :
    key => alarm.alarm_name
  }
}

output "alarm_arns" {
  description = "Map of CloudWatch metric alarm ARNs."

  value = {
    for key, alarm in aws_cloudwatch_metric_alarm.inventory :
    key => alarm.arn
  }
}