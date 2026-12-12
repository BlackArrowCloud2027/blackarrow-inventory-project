import logging

from botocore.exceptions import BotoCoreError, ClientError

from src.utils.tagging import evaluate_tag_compliance, normalize_tags

logger = logging.getLogger(__name__)


def collect_ec2_instances(session, region):
    """
    Collect EC2 instance inventory for an AWS region.
    """

    ec2 = session.client(
        "ec2",
        region_name=region
    )

    inventory = []

    try:
        paginator = ec2.get_paginator(
            "describe_instances"
        )

        for page in paginator.paginate():

            for reservation in page.get(
                "Reservations", []
            ):

                for instance in reservation.get(
                    "Instances", []
                ):

                    tags = normalize_tags(
                        instance.get("Tags", [])
                    )

                    compliance = evaluate_tag_compliance(
                        tags
                    )

                    state = instance.get(
                        "State", {}
                    ).get("Name", "unknown")

                    findings = []

                    if state == "stopped":
                        findings.append(
                            "Stopped instance - review necessity"
                        )

                    if not compliance["compliant"]:
                        findings.append(
                            "Missing required tags"
                        )

                    launch_time = instance.get(
                        "LaunchTime"
                    )

                    resource = {
                        "resource_type": "EC2",
                        "resource_id": instance.get(
                            "InstanceId"
                        ),
                        "name": tags.get(
                            "Name", "Unnamed"
                        ),
                        "region": region,
                        "availability_zone": instance.get(
                            "Placement", {}
                        ).get("AvailabilityZone"),
                        "instance_type": instance.get(
                            "InstanceType"
                        ),
                        "state": state,
                        "private_ip": instance.get(
                            "PrivateIpAddress"
                        ),
                        "public_ip": instance.get(
                            "PublicIpAddress"
                        ),
                        "vpc_id": instance.get(
                            "VpcId"
                        ),
                        "subnet_id": instance.get(
                            "SubnetId"
                        ),
                        "launch_time": (
                            launch_time.isoformat()
                            if launch_time
                            else None
                        ),
                        "environment": tags.get(
                            "Environment", ""
                        ),
                        "owner": tags.get(
                            "Owner", ""
                        ),
                        "cost_center": tags.get(
                            "CostCenter", ""
                        ),
                        "tag_compliant": compliance[
                            "compliant"
                        ],
                        "missing_tags": compliance[
                            "missing_tags"
                        ],
                        "findings": findings,
                        "tags": tags
                    }

                    inventory.append(resource)

        logger.info(
            "Collected %s EC2 instances in %s",
            len(inventory),
            region
        )

    except (ClientError, BotoCoreError):
        logger.exception(
            "Failed to collect EC2 inventory in %s",
            region
        )
        raise

    return inventory