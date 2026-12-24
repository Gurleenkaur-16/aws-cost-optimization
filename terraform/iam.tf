
# Existing Lambda execution role
resource "aws_iam_role" "lambda_execution_role" {
  name = "cost-optimization-role-0h84xewf"
  path = "/service-role/"

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Principal = {
          Service = "lambda.amazonaws.com"
        }
        Action = "sts:AssumeRole"
      }
    ]
  })

  max_session_duration = 3600
}

# S3 report upload permission
resource "aws_iam_role_policy" "s3_report_upload" {
  name = "EbsCleanupS3ReportUploadPolicy"
  role = aws_iam_role.lambda_execution_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "VisualEditor0"
        Effect   = "Allow"
        Action   = "s3:PutObject"
        Resource = "arn:aws:s3:::gurleen-aws-cost-reports/cleanup-reports/*"
      }
    ]
  })
}

# SNS notification permission
resource "aws_iam_role_policy" "sns_publish" {
  name = "EbsSnapshotCleanupSnsPublishPolicy"
  role = aws_iam_role.lambda_execution_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid      = "VisualEditor0"
        Effect   = "Allow"
        Action   = "sns:Publish"
        Resource = "arn:aws:sns:eu-west-1:758862546141:ebs-snapshot-cleanup-notifications"
      }
    ]
  })
}

# EC2 instance and volume read permissions
resource "aws_iam_role_policy" "ec2_describe" {
  name = "ec2"
  role = aws_iam_role.lambda_execution_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "VisualEditor0"
        Effect = "Allow"
        Action = [
          "ec2:DescribeInstances",
          "ec2:DescribeVolumes"
        ]
        Resource = "*"
      }
    ]
  })
}

# EBS snapshot permissions
resource "aws_iam_role_policy" "snapshot" {
  name = "snapshot"
  role = aws_iam_role.lambda_execution_role.id

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Sid    = "VisualEditor0"
        Effect = "Allow"
        Action = [
          "ec2:DeleteSnapshot",
          "ec2:CreateSnapshot",
          "ec2:DescribeSnapshots"
        ]
        Resource = "*"
      }
    ]
  })
}

# Existing CloudWatch managed policy attachment
resource "aws_iam_role_policy_attachment" "basic_execution" {
  role = aws_iam_role.lambda_execution_role.name

  policy_arn = "arn:aws:iam::758862546141:policy/service-role/AWSLambdaBasicExecutionRole-d4216a98-edcb-4a42-91ef-cee5b6ee245f"
}
