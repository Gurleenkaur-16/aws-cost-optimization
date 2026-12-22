import os
import json
import logging
import boto3
from botocore.exceptions import ClientError
from datetime import datetime, timezone, timedelta


# ---------------- LOGGING CONFIGURATION ----------------

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


# ---------------- CONFIGURATION ----------------

# Default retention period: 30 days
MINIMUM_AGE_DAYS = int(os.environ.get("MINIMUM_AGE_DAYS", "30"))
SNS_TOPIC_ARN = os.environ.get("SNS_TOPIC_ARN")
S3_BUCKET_NAME = os.environ.get("S3_BUCKET_NAME")

# Safety switches
DRY_RUN = True
DELETE_ENABLED = False

# Required cleanup approval tag
REQUIRED_TAG_KEY = "CleanupEligible"
REQUIRED_TAG_VALUE = "true"

# Protected snapshot tag
PROTECTED_TAG_KEY = "DoNotDelete"
PROTECTED_TAG_VALUE = "true"


def get_snapshot_tags(snapshot):
    """Convert AWS snapshot tags into a dictionary."""
    return {
        tag["Key"]: tag["Value"]
        for tag in snapshot.get("Tags", [])
    }


def lambda_handler(event, context):
    ec2 = boto3.client("ec2")

    cutoff_date = datetime.now(timezone.utc) - timedelta(
        days=MINIMUM_AGE_DAYS
    )

    checked = 0
    eligible = 0
    deleted = 0
    skipped = 0
    errors = 0

    logger.info("Starting EBS snapshot cleanup scan")
    logger.info("Minimum snapshot age: %s days", MINIMUM_AGE_DAYS)
    logger.info("Dry run: %s", DRY_RUN)
    logger.info("Deletion enabled: %s", DELETE_ENABLED)

    # Fetch all owned snapshots using pagination.
    paginator = ec2.get_paginator("describe_snapshots")

    for page in paginator.paginate(OwnerIds=["self"]):
        for snapshot in page.get("Snapshots", []):
            checked += 1

            snapshot_id = snapshot["SnapshotId"]
            volume_id = snapshot.get("VolumeId")
            start_time = snapshot["StartTime"]
            tags = get_snapshot_tags(snapshot)

            # Protect snapshots explicitly marked DoNotDelete=true.
            if tags.get(PROTECTED_TAG_KEY, "").lower() == PROTECTED_TAG_VALUE:
                logger.warning(
                    "SKIPPED %s: protected by tag.",
                    snapshot_id
                )
                skipped += 1
                continue

            # Require explicit cleanup approval.
            if tags.get(REQUIRED_TAG_KEY, "").lower() != REQUIRED_TAG_VALUE:
                logger.warning(
                    "SKIPPED %s: cleanup tag missing.",
                    snapshot_id
                )
                skipped += 1
                continue

            # Check snapshot age.
            if start_time > cutoff_date:
                logger.warning(
                    "SKIPPED %s: younger than %s days.",
                    snapshot_id,
                    MINIMUM_AGE_DAYS
                )
                skipped += 1
                continue

            # Do not delete snapshots without a known source volume.
            if not volume_id:
                logger.warning(
                    "SKIPPED %s: source volume ID unavailable.",
                    snapshot_id
                )
                skipped += 1
                continue

            # Check whether the source volume exists and is attached.
            try:
                volume_response = ec2.describe_volumes(
                    VolumeIds=[volume_id]
                )

                volumes = volume_response.get("Volumes", [])

                if not volumes:
                    logger.warning(
                        "SKIPPED %s: volume details unavailable.",
                        snapshot_id
                    )
                    skipped += 1
                    continue

                if volumes[0].get("Attachments"):
                    logger.warning(
                        "SKIPPED %s: source volume is attached.",
                        snapshot_id
                    )
                    skipped += 1
                    continue

                reason = "source volume has no attachments"

            except ClientError as error:
                error_code = error.response.get("Error", {}).get("Code")

                if error_code == "InvalidVolume.NotFound":
                    reason = "source volume no longer exists"
                else:
                    logger.exception(
                        "ERROR checking snapshot %s",
                        snapshot_id
                    )
                    errors += 1
                    continue

            eligible += 1

            # Both switches must permit deletion.
            if DRY_RUN or not DELETE_ENABLED:
                logger.info(
                    "DRY RUN: Would delete %s because %s.",
                    snapshot_id,
                    reason
                )
                continue

            try:
                ec2.delete_snapshot(SnapshotId=snapshot_id)

                logger.info(
                    "DELETED %s: %s.",
                    snapshot_id,
                    reason
                )
                deleted += 1

            except ClientError:
                logger.exception(
                    "ERROR deleting snapshot %s",
                    snapshot_id
                )
                errors += 1

    # Final execution summary.
    logger.info("---------- CLEANUP SUMMARY ----------")

    # Generate and upload cleanup report to S3.
    if S3_BUCKET_NAME:
        try:
            s3 = boto3.client("s3")

            report = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "checked": checked,
                "eligible": eligible,
                "deleted": deleted,
                "skipped": skipped,
                "errors": errors,
                "dry_run": DRY_RUN
            }

            report_key = (
                f"cleanup-reports/cleanup-report-"
                f"{datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')}.json"
            )

            s3.put_object(
                Bucket=S3_BUCKET_NAME,
                Key=report_key,
                Body=json.dumps(report, indent=4),
                ContentType="application/json"
            )

            logger.info(
                "S3 report uploaded successfully: %s",
                report_key
            )

        except ClientError:
            logger.exception("Failed to upload cleanup report to S3.")

    else:
        logger.warning("S3_BUCKET_NAME environment variable is missing.")

    logger.info("Snapshots checked: %s", checked)
    logger.info("Eligible for cleanup: %s", eligible)
    logger.info("Snapshots deleted: %s", deleted)
    logger.info("Snapshots skipped: %s", skipped)
    logger.info("Errors: %s", errors)
    logger.info("-------------------------------------")

    # Send cleanup summary through Amazon SNS.
    if SNS_TOPIC_ARN:
        try:
            sns = boto3.client("sns")

            message = (
                "EBS Snapshot Cleanup Report\n\n"
                f"Snapshots checked: {checked}\n"
                f"Eligible for cleanup: {eligible}\n"
                f"Snapshots deleted: {deleted}\n"
                f"Snapshots skipped: {skipped}\n"
                f"Errors: {errors}\n"
                f"Dry run: {DRY_RUN}"
            )

            sns.publish(
                TopicArn=SNS_TOPIC_ARN,
                Subject="EBS Snapshot Cleanup Report",
                Message=message
            )

            logger.info("SNS notification sent successfully.")

        except ClientError:
            logger.exception("Failed to send SNS notification.")

    else:
        logger.warning("SNS_TOPIC_ARN environment variable is missing.")

    return {
        "checked": checked,
        "eligible": eligible,
        "deleted": deleted,
        "skipped": skipped,
        "errors": errors,
        "dry_run": DRY_RUN
    }
