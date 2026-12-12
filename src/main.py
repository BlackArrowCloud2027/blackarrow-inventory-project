import json
import logging

import boto3

from src.collectors.ec2 import collect_ec2_instances
from src.config import AWS_REGION, PROJECT_NAME

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def main():

    session = boto3.Session(region_name=AWS_REGION)

    sts = session.client("sts")

    identity = sts.get_caller_identity()

    logger.info("Starting project: %s", PROJECT_NAME)

    logger.info("AWS account: %s", identity["Account"])

    logger.info("Scanning region: %s", AWS_REGION)

    inventory = collect_ec2_instances(session, AWS_REGION)

    print("\nEC2 RESOURCE INVENTORY")
    print("=" * 60)

    print(json.dumps(inventory, indent=4))

    stopped_instances = sum(
        1 for resource in inventory if resource["state"] == "stopped"
    )

    noncompliant_instances = sum(
        1 for resource in inventory if not resource["tag_compliant"]
    )

    print("\nINVENTORY SUMMARY")
    print("=" * 60)

    print(f"Total EC2 instances: {len(inventory)}")
    print(f"Stopped instances: {stopped_instances}")
    print(f"Noncompliant instances: {noncompliant_instances}")


if __name__ == "__main__":
    main()

import logging

from src.collectors.ebs import collect_ebs_volumes

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def main():

    session = boto3.Session(region_name=AWS_REGION)

    sts = session.client("sts")

    identity = sts.get_caller_identity()

    logger.info("Starting project: %s", PROJECT_NAME)

    logger.info("AWS account: %s", identity["Account"])

    logger.info("Scanning region: %s", AWS_REGION)

    # Collect AWS resources

    ec2_inventory = collect_ec2_instances(session, AWS_REGION)

    ebs_inventory = collect_ebs_volumes(session, AWS_REGION)

    inventory = ec2_inventory + ebs_inventory

    # EC2 metrics

    stopped_instances = sum(
        1 for resource in ec2_inventory if resource["state"] == "stopped"
    )

    # EBS metrics

    unattached_volumes = [
        resource
        for resource in ebs_inventory
        if resource["state"] == "available" and resource["attachment_count"] == 0
    ]

    unencrypted_volumes = sum(
        1 for resource in ebs_inventory if not resource["encrypted"]
    )

    total_storage = sum(resource["size_gb"] for resource in ebs_inventory)

    total_storage_cost = sum(
        resource["estimated_monthly_storage_cost_usd"]
        for resource in ebs_inventory
        if resource["estimated_monthly_storage_cost_usd"] is not None
    )

    unattached_storage_cost = sum(
        resource["estimated_monthly_storage_cost_usd"]
        for resource in unattached_volumes
        if resource["estimated_monthly_storage_cost_usd"] is not None
    )

    unpriced_volumes = sum(
        1
        for resource in ebs_inventory
        if resource["estimated_monthly_storage_cost_usd"] is None
    )

    # Governance metrics

    noncompliant_resources = sum(
        1 for resource in inventory if not resource["tag_compliant"]
    )

    # Output inventory

    print("\nAWS RESOURCE INVENTORY")
    print("=" * 60)

    print(json.dumps(inventory, indent=4))

    # Output summary

    print("\nINVENTORY SUMMARY")
    print("=" * 60)

    print(f"Total resources: {len(inventory)}")
    print(f"Total EC2 instances: {len(ec2_inventory)}")
    print(f"Stopped EC2 instances: {stopped_instances}")
    print(f"Total EBS volumes: {len(ebs_inventory)}")
    print(f"Unattached EBS volumes: {len(unattached_volumes)}")
    print(f"Unencrypted EBS volumes: {unencrypted_volumes}")
    print(f"Total EBS storage: {total_storage} GB")
    print(f"Noncompliant resources: {noncompliant_resources}")

    print("\nFINOPS SUMMARY")
    print("=" * 60)

    print(f"Estimated monthly EBS storage cost: ${total_storage_cost:.2f}")

    print(f"Estimated unattached storage cost: ${unattached_storage_cost:.2f}")

    print(
        f"Estimated annual unattached storage cost: ${unattached_storage_cost * 12:.2f}"
    )

    print(f"Volumes without pricing estimates: {unpriced_volumes}")

    if unpriced_volumes:
        print("WARNING: Cost estimates exclude unpriced volumes.")


if __name__ == "__main__":
    main()
