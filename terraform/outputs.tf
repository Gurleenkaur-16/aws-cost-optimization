
output "aws_region" {
  description = "AWS region used by this project"
  value       = var.aws_region
}

output "lambda_function_name" {
  description = "Existing Lambda function name"
  value       = var.lambda_function_name
}

output "s3_bucket_name" {
  description = "Existing S3 report bucket name"
  value       = var.s3_bucket_name
}

output "sns_topic_name" {
  description = "Existing SNS notification topic name"
  value       = var.sns_topic_name
}


output "lambda_execution_role_arn" {
  description = "Existing Lambda execution role ARN"
  value       = data.aws_iam_role.lambda_execution_role.arn
}
