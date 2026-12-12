import json
import logging

import boto3

from src.collectors.ec2 import collect_ec2_instances
from src.config import AWS_REGION, PROJECT_NAME

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)

logger = logging.getLogger(__name__)


def main():

    session = boto3.Session(
        region_name=AWS_REGION
    )

    sts = session.client("sts")

    identity = sts.get_caller_identity()

    logger.info(
        "Starting project: %s",
        PROJECT_NAME
    )

    logger.info(
        "AWS account: %s",
        identity["Account"]
    )

    logger.info(
        "Scanning region: %s",
        AWS_REGION
    )

    inventory = collect_ec2_instances(
        session,
        AWS_REGION
    )

    print("\nEC2 RESOURCE INVENTORY")
    print("=" * 60)

    print(
        json.dumps(
            inventory,
            indent=4
        )
    )

    stopped_instances = sum(
        1 for resource in inventory
        if resource["state"] == "stopped"
    )

    noncompliant_instances = sum(
        1 for resource in inventory
        if not resource["tag_compliant"]
    )

    print("\nINVENTORY SUMMARY")
    print("=" * 60)

    print(f"Total EC2 instances: {len(inventory)}")
    print(f"Stopped instances: {stopped_instances}")
    print(f"Noncompliant instances: {noncompliant_instances}")


if __name__ == "__main__":
    main()