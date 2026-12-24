output "bucket_name" {
  description = "Name of the inventory report bucket."
  value       = aws_s3_bucket.reports.id
}

output "bucket_arn" {
  description = "ARN of the inventory report bucket."
  value       = aws_s3_bucket.reports.arn
}

output "bucket_regional_domain_name" {
  description = "Regional domain name of the report bucket."
  value       = aws_s3_bucket.reports.bucket_regional_domain_name
}

output "report_prefix" {
  description = "S3 object prefix for inventory reports."
  value       = local.report_prefix
}

output "report_objects_arn" {
  description = "Scoped ARN for Lambda report publication."
  value       = "${aws_s3_bucket.reports.arn}/${local.report_prefix}/*"
}