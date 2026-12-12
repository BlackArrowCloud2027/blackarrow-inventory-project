import logging

from botocore.exceptions import BotoCoreError, ClientError

from src.utils.pricing import estimate_ebs_monthly_cost
from src.utils.tagging import evaluate_tag_compliance, normalize_tags

logger = logging.getLogger(__name__)


def collect_ebs_volumes(session, region):
    """
    Collect EBS volume inventory for an AWS region.
    """

    ec2 = session.client("ec2", region_name=region)

    inventory = []

    try:
        paginator = ec2.get_paginator("describe_volumes")

        for page in paginator.paginate():
            for volume in page.get("Volumes", []):
                tags = normalize_tags(volume.get("Tags", []))

                compliance = evaluate_tag_compliance(tags)

                state = volume.get("State", "unknown")

                volume_type = volume.get("VolumeType", "unknown")

                size_gb = volume.get("Size", 0)

                encrypted = volume.get("Encrypted", False)

                attachments = volume.get("Attachments", [])

                findings = []

                if state == "available" and not attachments:
                    findings.append("Unattached EBS volume - review necessity")

                if not encrypted:
                    findings.append("EBS volume is not encrypted")

                if volume_type == "gp2":
                    findings.append("Review migration from gp2 to gp3")

                if not compliance["compliant"]:
                    findings.append("Missing required tags")

                estimated_cost = estimate_ebs_monthly_cost(volume_type, size_gb, region)

                create_time = volume.get("CreateTime")

                attached_instances = [
                    attachment.get("InstanceId")
                    for attachment in attachments
                    if attachment.get("InstanceId")
                ]

                resource = {
                    "resource_type": "EBS",
                    "resource_id": volume.get("VolumeId"),
                    "name": tags.get("Name", "Unnamed"),
                    "region": region,
                    "availability_zone": volume.get("AvailabilityZone"),
                    "volume_type": volume_type,
                    "state": state,
                    "size_gb": size_gb,
                    "iops": volume.get("Iops"),
                    "throughput": volume.get("Throughput"),
                    "encrypted": encrypted,
                    "kms_key_id": volume.get("KmsKeyId"),
                    "snapshot_id": volume.get("SnapshotId"),
                    "attached_instances": attached_instances,
                    "attachment_count": len(attachments),
                    "create_time": (create_time.isoformat() if create_time else None),
                    "estimated_monthly_storage_cost_usd": (estimated_cost),
                    "environment": tags.get("Environment", ""),
                    "owner": tags.get("Owner", ""),
                    "cost_center": tags.get("CostCenter", ""),
                    "tag_compliant": compliance["compliant"],
                    "missing_tags": compliance["missing_tags"],
                    "findings": findings,
                    "tags": tags,
                }

                inventory.append(resource)

        logger.info("Collected %s EBS volumes in %s", len(inventory), region)

    except (ClientError, BotoCoreError):
        logger.exception("Failed to collect EBS inventory in %s", region)

        raise

    return inventory
