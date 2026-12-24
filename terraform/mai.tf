
provider "aws" {
  region = var.aws_region
}


data "aws_iam_role" "lambda_execution_role" {
  name = "cost-optimization-role-0h84xewf"
}

data "aws_lambda_function" "existing" {
  function_name = var.lambda_function_name
}

data "aws_s3_bucket" "reports" {
  bucket = var.s3_bucket_name
}

data "aws_sns_topic" "notifications" {
  name = var.sns_topic_name
}
