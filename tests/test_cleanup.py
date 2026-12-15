
import unittest
import io
from contextlib import redirect_stdout
from datetime import datetime, timezone, timedelta
from unittest.mock import MagicMock, patch

import ebs_stale_snapshosts as cleanup


class SnapshotCleanupTests(unittest.TestCase):

    def run_cleanup(self, snapshot):
        mock_ec2 = MagicMock()

        mock_ec2.get_paginator.return_value.paginate.return_value = [
            {"Snapshots": [snapshot]}
        ]

        mock_ec2.describe_volumes.return_value = {
            "Volumes": [{"Attachments": []}]
        }

        with patch.object(
            cleanup.boto3, "client", return_value=mock_ec2
        ), patch.object(
            cleanup, "MINIMUM_AGE_DAYS", 30
        ), patch.object(
            cleanup, "DRY_RUN", True
        ), patch.object(
            cleanup, "DELETE_ENABLED", False
        ):

            output = io.StringIO()

            with redirect_stdout(output):
                result = cleanup.lambda_handler({}, None)

        return result, output.getvalue(), mock_ec2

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

        result, logs, mock_ec2 = self.run_cleanup(snapshot)

        self.assertEqual(result["eligible"], 1)
        self.assertEqual(result["deleted"], 0)
        self.assertIn("DRY RUN: Would delete", logs)
        mock_ec2.delete_snapshot.assert_not_called()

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

        result, logs, mock_ec2 = self.run_cleanup(snapshot)

        self.assertEqual(result["eligible"], 0)
        self.assertEqual(result["skipped"], 1)
        self.assertIn("protected by tag", logs)
        mock_ec2.describe_volumes.assert_not_called()
        mock_ec2.delete_snapshot.assert_not_called()

    def test_recent_snapshot(self):
        snapshot = {
            "SnapshotId": "snap-recent",
            "VolumeId": "vol-789",
            "StartTime": datetime.now(timezone.utc),
            "Tags": [
                {"Key": "CleanupEligible", "Value": "true"}
            ]
        }

        result, logs, mock_ec2 = self.run_cleanup(snapshot)

        self.assertEqual(result["eligible"], 0)
        self.assertEqual(result["skipped"], 1)
        self.assertIn("younger than 30 days", logs)
        mock_ec2.describe_volumes.assert_not_called()
        mock_ec2.delete_snapshot.assert_not_called()


if __name__ == "__main__":
    unittest.main()
