import logging

from botocore.exceptions import BotoCoreError, ClientError

from src.config import RDS_MIN_BACKUP_RETENTION_DAYS
from src.utils.tagging import evaluate_tag_compliance, normalize_tags

logger = logging.getLogger(__name__)


def collect_rds_instances(session, region):
    rds = session.client("rds", region_name=region)
    inventory = []

    try:
        paginator = rds.get_paginator("describe_db_instances")

        for page in paginator.paginate():
            for database in page.get("DBInstances", []):
                resource_arn = database["DBInstanceArn"]

                raw_tags = database.get("TagList")

                if raw_tags is None:
                    response = rds.list_tags_for_resource(ResourceName=resource_arn)
                    raw_tags = response.get("TagList", [])

                tags = normalize_tags(raw_tags)
                compliance = evaluate_tag_compliance(tags)

                engine = database.get("Engine", "unknown")
                state = database.get("DBInstanceStatus", "unknown")
                encrypted = database.get("StorageEncrypted")
                publicly_accessible = database.get("PubliclyAccessible")
                multi_az = database.get("MultiAZ")
                backup_retention = database.get("BackupRetentionPeriod")
                deletion_protection = database.get("DeletionProtection")
                cluster_id = database.get("DBClusterIdentifier")
                cluster_managed = bool(cluster_id)

                findings = []

                if state == "stopped":
                    findings.append("Stopped RDS instance - review necessity")

                if encrypted is False:
                    findings.append("RDS storage is not encrypted")

                if publicly_accessible is True:
                    findings.append("RDS instance is publicly accessible")

                # Cluster-managed databases require cluster-level
                # availability, backup and deletion protection checks.
                if not cluster_managed:
                    if multi_az is False:
                        findings.append(
                            "Single-AZ deployment - review availability requirements"
                        )

                    if backup_retention == 0:
                        findings.append("Automated backups are disabled")
                    elif (
                        backup_retention is not None
                        and backup_retention < RDS_MIN_BACKUP_RETENTION_DAYS
                    ):
                        findings.append("Backup retention is below project policy")

                    if deletion_protection is False:
                        findings.append("Deletion protection is disabled")
                else:
                    findings.append(
                        "Cluster-managed database - cluster-level review required"
                    )

                if not compliance["compliant"]:
                    findings.append("Missing required tags")

                create_time = database.get("InstanceCreateTime")
                endpoint = database.get("Endpoint", {})

                resource = {
                    "resource_type": "RDS",
                    "resource_id": database.get("DBInstanceIdentifier"),
                    "resource_arn": resource_arn,
                    "name": tags.get("Name", database.get("DBInstanceIdentifier")),
                    "region": region,
                    "availability_zone": database.get("AvailabilityZone"),
                    "engine": engine,
                    "engine_version": database.get("EngineVersion"),
                    "instance_class": database.get("DBInstanceClass"),
                    "state": state,
                    "cluster_id": cluster_id,
                    "cluster_managed": cluster_managed,
                    "allocated_storage_gb": database.get("AllocatedStorage"),
                    "storage_type": database.get("StorageType"),
                    "iops": database.get("Iops"),
                    "storage_throughput": database.get("StorageThroughput"),
                    "encrypted": encrypted,
                    "kms_key_id": database.get("KmsKeyId"),
                    "publicly_accessible": publicly_accessible,
                    "multi_az": multi_az,
                    "backup_retention_days": backup_retention,
                    "deletion_protection": deletion_protection,
                    "auto_minor_version_upgrade": database.get(
                        "AutoMinorVersionUpgrade"
                    ),
                    "endpoint": endpoint.get("Address"),
                    "port": endpoint.get("Port"),
                    "vpc_id": database.get("DBSubnetGroup", {}).get("VpcId"),
                    "create_time": (create_time.isoformat() if create_time else None),
                    "environment": tags.get("Environment", ""),
                    "owner": tags.get("Owner", ""),
                    "cost_center": tags.get("CostCenter", ""),
                    "tag_compliant": compliance["compliant"],
                    "missing_tags": compliance["missing_tags"],
                    "findings": findings,
                    "tags": tags,
                }

                inventory.append(resource)

        logger.info(
            "Collected %s RDS instances in %s",
            len(inventory),
            region,
        )

    except (ClientError, BotoCoreError):
        logger.exception(
            "Failed to collect RDS inventory in %s",
            region,
        )
        raise

    return inventory
