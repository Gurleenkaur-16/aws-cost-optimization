# AWS Cloud Cost Optimization – Automated EBS Snapshot Cleanup

An AWS serverless automation project that identifies potentially stale EBS snapshots and helps prevent unnecessary AWS storage costs through safe cleanup checks, monitoring, notifications, and automated reporting.

## Project Overview

This project automates the identification of stale Amazon EBS snapshots using AWS Lambda and Python (Boto3).

It checks snapshot age, cleanup eligibility tags, and source volume attachment status before marking snapshots as eligible for cleanup.

The project follows a **safety-first approach**:
- Snapshots associated with attached volumes are protected.
- Snapshots whose source volumes no longer exist can be identified as cleanup candidates.
- Dry-run mode prevents accidental snapshot deletion.
- Execution reports are stored in Amazon S3.
- Notifications are sent through Amazon SNS.

## Architecture

```mermaid
flowchart TD
    A[EventBridge Scheduler] --> B[AWS Lambda]
    B --> C[Amazon EC2 / EBS]
    C --> D[Snapshot Eligibility Checks]
    D --> E[Attached Volume Protection]
    D --> F[Stale Snapshot Detection]
    B --> G[Amazon CloudWatch]
    B --> H[Amazon SNS]
    B --> I[Amazon S3 JSON Reports]
    J[Terraform] --> K[IAM Configuration]
    L[GitHub Actions] --> M[Python Unit Tests]
    L --> N[Terraform Format and Validate]
```

## AWS Services and Technologies

- AWS Lambda – Serverless execution of snapshot cleanup logic.
- Python – Automation and AWS resource management.
- Boto3 – AWS SDK for Python.
- Amazon EC2 / EBS – Snapshot and volume inspection.
- Amazon CloudWatch – Execution logs and monitoring.
- Amazon SNS – Email notifications.
- Amazon S3 – JSON execution reports.
- Amazon EventBridge Scheduler – Scheduled Lambda invocation.
- AWS IAM – Least-privilege permissions for AWS services.
- Terraform – Infrastructure configuration and IAM management.
- GitHub Actions – Automated testing and Terraform validation.
- Git and GitHub – Version control and project management.

## Key Features

### 1. Automated EBS Snapshot Inspection
- Retrieves snapshots owned by the AWS account.
- Checks snapshot age using a configurable retention period.
- Checks the required cleanup eligibility tag.
- Identifies snapshots that may qualify for cleanup.

### 2. Safe Cleanup Logic
- Protects snapshots whose source volumes are attached to EC2 instances.
- Identifies eligible snapshots when their source volumes no longer exist.
- Uses dry-run mode to prevent actual deletion.

### 3. CloudWatch Logging
- Logs cleanup execution details.
- Records eligible, skipped, deleted, and failed snapshot counts.
- Helps troubleshoot execution issues.

### 4. SNS Notifications
- Sends email notifications containing cleanup execution summaries.

### 5. S3 JSON Reporting
- Generates timestamped JSON reports.
- Stores reports in the `cleanup-reports/` prefix.
- Records snapshot cleanup execution statistics.

### 6. EventBridge Scheduler
- Configured and tested a one-time scheduled Lambda invocation.
- Verified the execution through CloudWatch, SNS, and S3.

### 7. Terraform Infrastructure Management
- Used Terraform to manage existing IAM role configuration and policies.
- Imported existing IAM resources into Terraform state.
- Verified configuration using Terraform plan and validate.

### 8. GitHub Actions CI
- Runs automated Python unit tests.
- Checks Terraform formatting.
- Initializes Terraform without accessing remote state.
- Validates Terraform configuration.

## Real AWS Testing

The implementation was tested using actual AWS EC2 and EBS resources.

| Test scenario | Snapshots checked | Eligible | Skipped | Deleted |
|---|---:|---:|---:|---:|
| Source volume attached | 1 | 0 | 1 | 0 |
| Source volume no longer exists | 1 | 1 | 0 | 0 |

**Test results:**
- Attached-volume protection verified successfully.
- Missing-source-volume detection verified successfully.
- S3 JSON report upload verified.
- SNS notification delivery verified.
- CloudWatch execution logs verified.
- No snapshots were actually deleted during testing.

## Safety Configuration

The project uses the following safety settings:

```python
MINIMUM_AGE_DAYS = 30
DRY_RUN = True
DELETE_ENABLED = False
```

The retention period can be configured through the Lambda environment variable `MINIMUM_AGE_DAYS`.

Actual snapshot deletion remains disabled in the tested configuration.

## Repository Structure

```text
aws-cost-optimization/
│
├── .github/
│   └── workflows/
│       ├── tests.yml
│       └── terraform.yml
│
├── terraform/
│   ├── iam.tf
│   ├── mai.tf
│   ├── outputs.tf
│   ├── variables.tf
│   ├── versions.tf
│   └── .terraform.lock.hcl
│
├── tests/
│   └── test_cleanup.py
│
├── screenshots/
│
├── ebs_stale_snapshosts.py
├── .gitignore
└── README.md
```

## Learning Outcomes

- Implemented serverless automation using AWS Lambda and Boto3.
- Worked with EBS snapshots and EC2 volume attachment checks.
- Implemented safe cleanup logic using dry-run execution.
- Integrated CloudWatch, SNS, and S3.
- Managed existing IAM resources using Terraform.
- Implemented automated testing and infrastructure validation using GitHub Actions.

## Future Improvements

- Implement configurable cleanup approval workflows.
- Add cost and storage usage analysis.
- Introduce additional reporting and alerting capabilities.
- Add production-ready scheduling and operational safeguards.

## Author

**Gurleen Kaur**
