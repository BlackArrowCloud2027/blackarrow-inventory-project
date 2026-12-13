import json
import logging

import boto3

from src.analysis.engine import analyze_inventory
from src.collectors.ebs import collect_ebs_volumes
from src.collectors.ec2 import collect_ec2_instances
from src.collectors.rds import collect_rds_instances
from src.collectors.s3 import collect_s3_buckets
from src.config import AWS_REGION, PROJECT_NAME
from src.utils.reporting import generate_reports

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)


def main():
    session = boto3.Session(region_name=AWS_REGION)
    sts = session.client("sts")
    identity = sts.get_caller_identity()

    logger.info("Starting project: %s", PROJECT_NAME)
    logger.info("AWS account: %s", identity["Account"])
    logger.info("Scanning region: %s", AWS_REGION)

    # ---------------------------------------------------------
    # AWS RESOURCE COLLECTION
    # ---------------------------------------------------------

    ec2_inventory = collect_ec2_instances(session, AWS_REGION)
    ebs_inventory = collect_ebs_volumes(session, AWS_REGION)
    rds_inventory = collect_rds_instances(session, AWS_REGION)
    s3_inventory = collect_s3_buckets(session, AWS_REGION)

    inventory = ec2_inventory + ebs_inventory + rds_inventory + s3_inventory

    # ---------------------------------------------------------
    # CENTRALIZED ANALYSIS
    # ---------------------------------------------------------

    logger.info("Starting centralized inventory analysis")

    analysis = analyze_inventory(inventory)

    logger.info(
        "Analysis completed: %s resources, %s findings",
        analysis["total_resources"],
        analysis["total_findings"],
    )

    # ---------------------------------------------------------
    # REPORT GENERATION
    # ---------------------------------------------------------

    logger.info("Generating inventory and governance reports")

    report_results = generate_reports(inventory, analysis)

    logger.info(
        "Successfully generated %s reports",
        report_results["report_count"],
    )

    # ---------------------------------------------------------
    # EC2 METRICS
    # ---------------------------------------------------------

    stopped_instances = sum(
        1 for resource in ec2_inventory if resource["state"] == "stopped"
    )

    # ---------------------------------------------------------
    # EBS METRICS
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # TAGGING METRICS
    # ---------------------------------------------------------

    noncompliant_resources = sum(
        1 for resource in inventory if resource["tag_compliant"] is False
    )

    unknown_tag_compliance = sum(
        1 for resource in inventory if resource["tag_compliant"] is None
    )

    # ---------------------------------------------------------
    # RDS METRICS
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # S3 METRICS
    # ---------------------------------------------------------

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

    # ---------------------------------------------------------
    # RAW RESOURCE INVENTORY
    # ---------------------------------------------------------

    print("\nAWS RESOURCE INVENTORY")
    print("=" * 70)
    print(json.dumps(inventory, indent=4))

    # ---------------------------------------------------------
    # INVENTORY SUMMARY
    # ---------------------------------------------------------

    print("\nINVENTORY SUMMARY")
    print("=" * 70)

    print(f"Total resources: {len(inventory)}")
    print(f"Total EC2 instances: {len(ec2_inventory)}")
    print(f"Total EBS volumes: {len(ebs_inventory)}")
    print(f"Total RDS instances: {len(rds_inventory)}")
    print(f"Total S3 buckets: {len(s3_inventory)}")
    print(f"Noncompliant resources: {noncompliant_resources}")
    print(f"Unknown tag compliance: {unknown_tag_compliance}")

    # ---------------------------------------------------------
    # EC2 SUMMARY
    # ---------------------------------------------------------

    print("\nEC2 INVENTORY SUMMARY")
    print("=" * 70)

    print(f"Total EC2 instances: {len(ec2_inventory)}")
    print(f"Stopped EC2 instances: {stopped_instances}")

    # ---------------------------------------------------------
    # EBS SUMMARY
    # ---------------------------------------------------------

    print("\nEBS INVENTORY SUMMARY")
    print("=" * 70)

    print(f"Total EBS volumes: {len(ebs_inventory)}")
    print(f"Unattached EBS volumes: {len(unattached_volumes)}")
    print(f"Unencrypted EBS volumes: {unencrypted_volumes}")
    print(f"Total EBS storage: {total_storage} GB")

    # ---------------------------------------------------------
    # RDS SUMMARY
    # ---------------------------------------------------------

    print("\nRDS INVENTORY SUMMARY")
    print("=" * 70)

    print(f"Total RDS instances: {len(rds_inventory)}")
    print(f"Stopped databases: {stopped_databases}")
    print(f"Unencrypted databases: {unencrypted_databases}")
    print(f"Publicly accessible databases: {public_databases}")
    print(f"Single-AZ standalone databases: {single_az_databases}")
    print(f"Databases without deletion protection: {unprotected_databases}")
    print(f"Cluster-managed databases: {cluster_managed_databases}")

    # ---------------------------------------------------------
    # S3 SUMMARY
    # ---------------------------------------------------------

    print("\nS3 INVENTORY SUMMARY")
    print("=" * 70)

    print(f"Total S3 buckets: {len(s3_inventory)}")
    print(f"Incomplete public access block: {incomplete_public_access_block}")
    print(f"Public bucket policies: {public_bucket_policies}")
    print(f"Buckets without versioning: {unversioned_buckets}")
    print(f"Buckets without lifecycle rules: {buckets_without_lifecycle}")
    print(f"Buckets without access logging: {buckets_without_logging}")
    print(f"KMS-encrypted buckets: {kms_encrypted_buckets}")
    print(f"Buckets with incomplete checks: {buckets_with_incomplete_checks}")

    # ---------------------------------------------------------
    # EBS STORAGE COST SUMMARY
    # ---------------------------------------------------------

    print("\nEBS STORAGE COST SUMMARY")
    print("=" * 70)

    print(f"Estimated monthly EBS storage cost: ${total_storage_cost:,.2f}")
    print(f"Estimated unattached storage cost: ${unattached_storage_cost:,.2f}")
    print(
        f"Estimated annual unattached storage cost: "
        f"${unattached_storage_cost * 12:,.2f}"
    )
    print(f"Volumes without pricing estimates: {unpriced_volumes}")

    if unpriced_volumes:
        print("WARNING: Cost estimates exclude unpriced volumes.")

    # ---------------------------------------------------------
    # CENTRALIZED GOVERNANCE ANALYSIS
    # ---------------------------------------------------------

    print("\nBLACK ARROW CLOUD - CENTRALIZED GOVERNANCE ANALYSIS")
    print("=" * 70)

    print(f"Total resources: {analysis['total_resources']}")
    print(f"Total findings: {analysis['total_findings']}")

    print("\nRESOURCE DISTRIBUTION")
    print("-" * 70)

    for resource_type, count in analysis["resource_counts"].items():
        print(f"{resource_type}: {count}")

    print("\nFINDINGS BY SEVERITY")
    print("-" * 70)

    for severity, count in analysis["severity_counts"].items():
        print(f"{severity}: {count}")

    print("\nFINDINGS BY CATEGORY")
    print("-" * 70)

    for category, count in analysis["category_counts"].items():
        print(f"{category}: {count}")

    # ---------------------------------------------------------
    # TAGGING COMPLIANCE ANALYSIS
    # ---------------------------------------------------------

    tag_compliance = analysis["tag_compliance"]

    print("\nTAGGING COMPLIANCE")
    print("-" * 70)

    print(f"Compliant resources: {tag_compliance['compliant_resources']}")
    print(f"Noncompliant resources: {tag_compliance['noncompliant_resources']}")
    print(f"Unknown resources: {tag_compliance['unknown_resources']}")

    compliance = tag_compliance["compliance_percentage"]
    coverage = tag_compliance["assessment_coverage_percentage"]

    if compliance is not None:
        print(f"Compliance percentage: {compliance:.2f}%")
    else:
        print("Compliance percentage: N/A")

    if coverage is not None:
        print(f"Assessment coverage: {coverage:.2f}%")
    else:
        print("Assessment coverage: N/A")

    print("\nMISSING REQUIRED TAGS")
    print("-" * 70)

    for tag, count in tag_compliance["missing_tag_counts"].items():
        print(f"{tag}: {count}")

    # ---------------------------------------------------------
    # RESOURCE OWNERSHIP
    # ---------------------------------------------------------

    print("\nRESOURCE OWNERSHIP")
    print("-" * 70)

    for owner, details in analysis["ownership"].items():
        print(f"{owner}: {details['resource_count']} resources")

    print("\nCOST CENTER DISTRIBUTION")
    print("-" * 70)

    for cost_center, details in analysis["cost_centers"].items():
        print(f"{cost_center}: {details['resource_count']} resources")

    # ---------------------------------------------------------
    # FINOPS OPTIMIZATION ANALYSIS
    # ---------------------------------------------------------

    finops = analysis["finops"]

    print("\nFINOPS COST OPTIMIZATION")
    print("-" * 70)

    storage_cost = finops["estimated_monthly_ebs_storage_cost_usd"]
    monthly_savings = finops["estimated_monthly_savings_usd"]
    annual_savings = finops["estimated_annual_savings_usd"]

    print(f"Estimated monthly EBS storage cost: ${storage_cost:,.2f}")
    print(f"Estimated monthly savings: ${monthly_savings:,.2f}")
    print(f"Estimated annual savings: ${annual_savings:,.2f}")
    print(f"Optimization opportunities: {finops['opportunity_count']}")
    print(f"Unpriced EBS volumes: {finops['unpriced_ebs_volumes']}")
    print(f"Unpriced opportunities: {finops['unpriced_opportunities']}")
    print(f"Estimate scope: {finops['estimate_scope']}")

    # ---------------------------------------------------------
    # PRIORITIZED FINDINGS
    # ---------------------------------------------------------

    print("\nPRIORITIZED FINDINGS")
    print("-" * 70)

    for finding in analysis["findings"]:
        print(
            f"[{finding['severity']}] "
            f"{finding['finding_id']} | "
            f"{finding['resource_type']} | "
            f"{finding['resource_id']} | "
            f"{finding['message']}"
        )

    # ---------------------------------------------------------
    # GENERATED REPORTS
    # ---------------------------------------------------------

    print("\nGENERATED REPORTS")
    print("-" * 70)

    print(f"Report directory: {report_results['report_directory']}")
    print(f"Reports generated: {report_results['report_count']}")

    for report_file in report_results["files"]:
        print(f"  - {report_file}")

    print("\n" + "=" * 70)
    print("BLACK ARROW CLOUD - INVENTORY SCAN COMPLETE")
    print("=" * 70)


if __name__ == "__main__":
    main()
