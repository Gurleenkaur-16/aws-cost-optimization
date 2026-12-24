
variable "aws_region" {
  description = "AWS region where project resources exist"
  type        = string
  default     = "eu-west-1"
}

variable "lambda_function_name" {
  description = "Existing AWS Lambda function name"
  type        = string
  default     = "cost-optimization"
}

variable "s3_bucket_name" {
  description = "Existing S3 bucket for cleanup reports"
  type        = string
  default     = "gurleen-aws-cost-reports"
}

variable "sns_topic_name" {
  description = "Existing SNS notification topic"
  type        = string
  default     = "ebs-snapshot-cleanup-notifications"
}
