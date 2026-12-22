
import unittest
import json
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch

import ebs_stale_snapshosts as cleanup


class SnapshotCleanupTests(unittest.TestCase):

    def run_cleanup(self, snapshot):
        mock_ec2 = MagicMock()
        mock_sns = MagicMock()
        mock_s3 = MagicMock()

        mock_ec2.get_paginator.return_value.paginate.return_value = [
            {"Snapshots": [snapshot]}
        ]

        mock_ec2.describe_volumes.return_value = {
            "Volumes": [{"Attachments": []}]
        }

        def mock_boto3_client(service):
            if service == "ec2":
                return mock_ec2
            if service == "sns":
                return mock_sns
            if service == "s3":
                return mock_s3
            raise ValueError(f"Unexpected AWS service: {service}")

        with patch.object(
            cleanup.boto3, "client", side_effect=mock_boto3_client
        ), patch.object(
            cleanup, "MINIMUM_AGE_DAYS", 30
        ), patch.object(
            cleanup, "DRY_RUN", True
        ), patch.object(
            cleanup, "DELETE_ENABLED", False
        ), patch.object(
            cleanup, "SNS_TOPIC_ARN",
            "arn:aws:sns:eu-west-1:123456789012:test-topic"
        ), patch.object(
            cleanup, "S3_BUCKET_NAME", "test-cleanup-reports"
        ):

            result = cleanup.lambda_handler({}, None)

        return result, mock_ec2, mock_sns, mock_s3

    def assert_s3_report_uploaded(self, mock_s3):
        mock_s3.put_object.assert_called_once()

        upload_args = mock_s3.put_object.call_args.kwargs

        self.assertEqual(
            upload_args["Bucket"], "test-cleanup-reports"
        )
        self.assertTrue(
            upload_args["Key"].startswith(
                "cleanup-reports/cleanup-report-"
            )
        )
        self.assertEqual(
            upload_args["ContentType"], "application/json"
        )

        report = json.loads(upload_args["Body"])
        self.assertTrue(report["dry_run"])

    def test_eligible_snapshot(self):
        snapshot = {
            "SnapshotId": "snap-eligible",
            "VolumeId": "vol-123",
            "StartTime": datetime.now(timezone.utc)
            - timedelta(days=60),
            "Tags": [
                {"Key": "CleanupEligible", "Value": "true"}
            ]
        }

        result, mock_ec2, mock_sns, mock_s3 = self.run_cleanup(snapshot)

        self.assertEqual(result["checked"], 1)
        self.assertEqual(result["eligible"], 1)
        self.assertEqual(result["deleted"], 0)
        self.assertEqual(result["skipped"], 0)
        self.assertTrue(result["dry_run"])

        mock_ec2.delete_snapshot.assert_not_called()
        mock_sns.publish.assert_called_once()
        self.assert_s3_report_uploaded(mock_s3)

    def test_protected_snapshot(self):
        snapshot = {
            "SnapshotId": "snap-protected",
            "VolumeId": "vol-456",
            "StartTime": datetime.now(timezone.utc)
            - timedelta(days=60),
            "Tags": [
                {"Key": "CleanupEligible", "Value": "true"},
                {"Key": "DoNotDelete", "Value": "true"}
            ]
        }

        result, mock_ec2, mock_sns, mock_s3 = self.run_cleanup(snapshot)

        self.assertEqual(result["checked"], 1)
        self.assertEqual(result["eligible"], 0)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["deleted"], 0)

        mock_ec2.describe_volumes.assert_not_called()
        mock_ec2.delete_snapshot.assert_not_called()
        mock_sns.publish.assert_called_once()
        self.assert_s3_report_uploaded(mock_s3)

    def test_recent_snapshot(self):
        snapshot = {
            "SnapshotId": "snap-recent",
            "VolumeId": "vol-789",
            "StartTime": datetime.now(timezone.utc),
            "Tags": [
                {"Key": "CleanupEligible", "Value": "true"}
            ]
        }

        result, mock_ec2, mock_sns, mock_s3 = self.run_cleanup(snapshot)

        self.assertEqual(result["checked"], 1)
        self.assertEqual(result["eligible"], 0)
        self.assertEqual(result["skipped"], 1)
        self.assertEqual(result["deleted"], 0)

        mock_ec2.describe_volumes.assert_not_called()
        mock_ec2.delete_snapshot.assert_not_called()
        mock_sns.publish.assert_called_once()
        self.assert_s3_report_uploaded(mock_s3)


if __name__ == "__main__":
    unittest.main()
