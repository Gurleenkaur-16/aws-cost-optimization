
import os
import logging
import boto3
from botocore.exceptions import ClientError
from datetime import datetime, timezone, timedelta

# ---------------- LOGGING CONFIGURATION ----------------

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# ---------------- CONFIGURATION ----------------

# Read retention period from Lambda environment variable.
# Default value is 30 days.
MINIMUM_AGE_DAYS = int(os.environ.get("MINIMUM_AGE_DAYS", "30"))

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
                print(f"SKIPPED {snapshot_id}: protected by tag.")
                skipped += 1
                continue

            # Require explicit cleanup approval.
            if tags.get(REQUIRED_TAG_KEY, "").lower() != REQUIRED_TAG_VALUE:
                print(f"SKIPPED {snapshot_id}: cleanup tag missing.")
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
                    print(
                        f"SKIPPED {snapshot_id}: "
                        "volume details unavailable."
                    )
                    skipped += 1
                    continue

                if volumes[0].get("Attachments"):
                    print(
                        f"SKIPPED {snapshot_id}: "
                        "source volume is attached."
                    )
                    skipped += 1
                    continue

                reason = "source volume has no attachments"

            except ClientError as error:
                error_code = error.response.get("Error", {}).get("Code")

                if error_code == "InvalidVolume.NotFound":
                    reason = "source volume no longer exists"
                else:
                    print(f"ERROR checking {snapshot_id}: {error}")
                    errors += 1
                    continue

            eligible += 1

            # Both switches must permit deletion.
            if DRY_RUN or not DELETE_ENABLED:
                print(
                    f"DRY RUN: Would delete {snapshot_id} "
                    f"because {reason}."
                )
                continue

            try:
                ec2.delete_snapshot(SnapshotId=snapshot_id)
                print(f"DELETED {snapshot_id}: {reason}.")
                deleted += 1

            except ClientError as error:
                print(f"ERROR deleting {snapshot_id}: {error}")
                errors += 1

    # Final execution summary.
    print("---------- CLEANUP SUMMARY ----------")
    print(f"Snapshots checked: {checked}")
    print(f"Eligible for cleanup: {eligible}")
    print(f"Snapshots deleted: {deleted}")
    print(f"Snapshots skipped: {skipped}")
    print(f"Errors: {errors}")
    print("-------------------------------------")

    return {
        "checked": checked,
        "eligible": eligible,
        "deleted": deleted,
        "skipped": skipped,
        "errors": errors,
        "dry_run": DRY_RUN
    }
