output "function_name" {
  description = "Name of the inventory Lambda function."
  value       = aws_lambda_function.inventory.function_name
}

output "function_arn" {
  description = "ARN of the inventory Lambda function."
  value       = aws_lambda_function.inventory.arn
}

output "invoke_arn" {
  description = "Invocation ARN of the Lambda function."
  value       = aws_lambda_function.inventory.invoke_arn
}

output "runtime" {
  description = "Lambda runtime."
  value       = aws_lambda_function.inventory.runtime
}

output "memory_size" {
  description = "Lambda memory allocation."
  value       = aws_lambda_function.inventory.memory_size
}

output "timeout" {
  description = "Lambda execution timeout."
  value       = aws_lambda_function.inventory.timeout
}

output "deployment_package_hash" {
  description = "Base64-encoded SHA-256 deployment package hash."
  value       = aws_lambda_function.inventory.source_code_hash
}