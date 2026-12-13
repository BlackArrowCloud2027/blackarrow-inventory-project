import json
import logging

import boto3

from src.collectors.ebs import collect_ebs_volumes
from src.collectors.ec2 import collect_ec2_instances
from src.collectors.rds import collect_rds_instances
from src.collectors.s3 import collect_s3_buckets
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

    ec2_inventory = collect_ec2_instances(session, AWS_REGION)
    ebs_inventory = collect_ebs_volumes(session, AWS_REGION)
    rds_inventory = collect_rds_instances(session, AWS_REGION)
    s3_inventory = collect_s3_buckets(session, AWS_REGION)

    inventory = ec2_inventory + ebs_inventory + rds_inventory + s3_inventory

    stopped_instances = sum(
        1 for resource in ec2_inventory if resource["state"] == "stopped"
    )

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

    noncompliant_resources = sum(
        1 for resource in inventory if resource["tag_compliant"] is False
    )
    unknown_tag_compliance = sum(
        1 for resource in inventory if resource["tag_compliant"] is None
    )

    stopped_databases = sum(
        1 for resource in rds_inventory if resource["state"] == "stopped"
    )

    unencrypted_databases = sum(
        1 for resource in rds_inventory if resource["encrypted"] is False
    )

    public_databases = sum(
        1 for resource in rds_inventory if resource["publicly_accessible"] is True
    )

    single_az_databases = sum(
        1
        for resource in rds_inventory
        if not resource["cluster_managed"] and resource["multi_az"] is False
    )

    unprotected_databases = sum(
        1
        for resource in rds_inventory
        if not resource["cluster_managed"] and resource["deletion_protection"] is False
    )

    cluster_managed_databases = sum(
        1 for resource in rds_inventory if resource["cluster_managed"]
    )

    incomplete_public_access_block = sum(
        1 for resource in s3_inventory if resource["public_access_blocked"] is False
    )

    public_bucket_policies = sum(
        1 for resource in s3_inventory if resource["public_policy"] is True
    )

    unversioned_buckets = sum(
        1
        for resource in s3_inventory
        if resource["versioning"] is not None and resource["versioning"] != "Enabled"
    )

    buckets_without_lifecycle = sum(
        1 for resource in s3_inventory if resource["enabled_lifecycle_rule_count"] == 0
    )

    buckets_without_logging = sum(
        1 for resource in s3_inventory if resource["logging_enabled"] is False
    )

    kms_encrypted_buckets = sum(
        1
        for resource in s3_inventory
        if any(
            encryption_type in ("aws:kms", "aws:kms:dsse")
            for encryption_type in resource["encryption_types"]
        )
    )

    buckets_with_incomplete_checks = sum(
        1
        for resource in s3_inventory
        if "access_denied" in resource["configuration_checks"].values()
    )

    print("\nRDS INVENTORY SUMMARY")
    print("=" * 60)
    print(f"Total RDS instances: {len(rds_inventory)}")
    print(f"Stopped databases: {stopped_databases}")
    print(f"Unencrypted databases: {unencrypted_databases}")
    print(f"Publicly accessible databases: {public_databases}")
    print(f"Single-AZ standalone databases: {single_az_databases}")
    print(f"Databases without deletion protection: {unprotected_databases}")
    print(f"Cluster-managed databases: {cluster_managed_databases}")

    print("\nAWS RESOURCE INVENTORY")
    print("=" * 60)
    print(json.dumps(inventory, indent=4))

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
    print(f"Unknown tag compliance: {unknown_tag_compliance}")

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

    print("\nS3 INVENTORY SUMMARY")
    print("=" * 60)
    print(f"Total S3 buckets: {len(s3_inventory)}")
    print(f"Incomplete public access block: {incomplete_public_access_block}")
    print(f"Public bucket policies: {public_bucket_policies}")
    print(f"Buckets without versioning: {unversioned_buckets}")
    print(f"Buckets without lifecycle rules: {buckets_without_lifecycle}")
    print(f"Buckets without access logging: {buckets_without_logging}")
    print(f"KMS-encrypted buckets: {kms_encrypted_buckets}")
    print(f"Buckets with incomplete checks: {buckets_with_incomplete_checks}")


if __name__ == "__main__":
    main()
