import logging
from collections import Counter
from datetime import UTC, datetime
from time import perf_counter

import boto3
from botocore.exceptions import BotoCoreError, ClientError

from src.collectors.ebs import collect_ebs_volumes
from src.collectors.ec2 import collect_ec2_instances
from src.collectors.rds import collect_rds_instances
from src.collectors.s3 import collect_s3_buckets
from src.config import AWS_REGION, PROJECT_NAME
from src.utils.regions import get_scan_regions

logger = logging.getLogger(__name__)


def execute_collector(
    collector,
    session,
    service,
    region,
    scope="regional",
):
    """Execute an AWS collector and capture its scan status."""

    started_at = datetime.now(UTC).isoformat()
    start_time = perf_counter()

    logger.info(
        "Starting %s collector | Region: %s | Scope: %s",
        service,
        region,
        scope,
    )

    resources = []
    error = None
    status = "SUCCESS"

    try:
        resources = collector(session, region)

    except ClientError as exc:
        status = "FAILED"

        error = {
            "error_type": type(exc).__name__,
            "error_code": exc.response.get("Error", {}).get("Code", "Unknown"),
            "message": exc.response.get("Error", {}).get("Message", str(exc)),
        }

        logger.error(
            "%s collector failed in %s: %s",
            service,
            region,
            error["error_code"],
        )

    except BotoCoreError as exc:
        status = "FAILED"

        error = {
            "error_type": type(exc).__name__,
            "error_code": "BotoCoreError",
            "message": str(exc),
        }

        logger.error(
            "%s collector failed in %s: %s",
            service,
            region,
            str(exc),
        )

    duration = round(perf_counter() - start_time, 3)

    scan_result = {
        "service": service,
        "region": region,
        "scope": scope,
        "status": status,
        "resource_count": len(resources),
        "started_at": started_at,
        "completed_at": datetime.now(UTC).isoformat(),
        "duration_seconds": duration,
        "error": error,
    }

    logger.info(
        "%s collector completed | Region: %s | "
        "Status: %s | Resources: %s | Duration: %.3fs",
        service,
        region,
        status,
        len(resources),
        duration,
    )

    return resources, scan_result


def collect_regional_inventory(session, regions):
    """Collect EC2, EBS and RDS resources across selected regions."""

    inventory = []
    scan_results = []

    regional_collectors = (
        ("EC2", collect_ec2_instances),
        ("EBS", collect_ebs_volumes),
        ("RDS", collect_rds_instances),
    )

    for region in regions:
        logger.info(
            "Starting regional inventory: %s",
            region,
        )

        for service, collector in regional_collectors:
            resources, scan_result = execute_collector(
                collector=collector,
                session=session,
                service=service,
                region=region,
                scope="regional",
            )

            inventory.extend(resources)
            scan_results.append(scan_result)

        logger.info(
            "Regional inventory completed: %s",
            region,
        )

    return inventory, scan_results


def collect_global_inventory(session, primary_region):
    """Collect account-wide resources once per inventory run."""

    inventory = []
    scan_results = []

    resources, scan_result = execute_collector(
        collector=collect_s3_buckets,
        session=session,
        service="S3",
        region=primary_region,
        scope="account-wide",
    )

    inventory.extend(resources)
    scan_results.append(scan_result)

    return inventory, scan_results


def summarize_scan_results(scan_results):
    """Calculate collection success and failure statistics."""

    total_scans = len(scan_results)

    successful_scans = sum(
        1 for result in scan_results if result["status"] == "SUCCESS"
    )

    failed_scans = sum(1 for result in scan_results if result["status"] == "FAILED")

    success_percentage = (
        round(successful_scans / total_scans * 100, 2) if total_scans else None
    )

    if total_scans == 0 or successful_scans == 0:
        overall_status = "FAILED"
    elif failed_scans:
        overall_status = "PARTIAL"
    else:
        overall_status = "SUCCESS"

    return {
        "overall_status": overall_status,
        "total_scans": total_scans,
        "successful_scans": successful_scans,
        "failed_scans": failed_scans,
        "scan_success_percentage": success_percentage,
    }


def summarize_scan_coverage(scan_results):
    """Calculate regional and service-level scan coverage."""

    regional_coverage = {}
    service_coverage = {}

    for result in scan_results:
        service = result["service"]
        region = result["region"]

        service_coverage.setdefault(service, []).append(result)

        if result["scope"] == "regional":
            regional_coverage.setdefault(region, []).append(result)

    return {
        "regional_coverage": {
            region: summarize_scan_results(results)
            for region, results in sorted(regional_coverage.items())
        },
        "service_coverage": {
            service: summarize_scan_results(results)
            for service, results in sorted(service_coverage.items())
        },
        "failed_scan_details": [
            {
                "service": result["service"],
                "region": result["region"],
                "scope": result["scope"],
                "error": result["error"],
            }
            for result in scan_results
            if result["status"] == "FAILED"
        ],
        "successful_empty_scans": [
            {
                "service": result["service"],
                "region": result["region"],
                "scope": result["scope"],
            }
            for result in scan_results
            if result["status"] == "SUCCESS" and result["resource_count"] == 0
        ],
    }


def summarize_resource_distribution(inventory):
    """Summarize collected resources by service and region."""

    service_counts = Counter()
    region_counts = Counter()

    for resource in inventory:
        service = resource.get(
            "resource_type",
            "Unknown",
        )

        region = resource.get("region") or "Unknown"

        service_counts[service] += 1
        region_counts[region] += 1

    return {
        "resources_by_service": dict(sorted(service_counts.items())),
        "resources_by_region": dict(sorted(region_counts.items())),
    }


def run_inventory(session=None, primary_region=AWS_REGION):
    """Execute the complete AWS resource inventory workflow."""

    started_at = datetime.now(UTC).isoformat()
    start_time = perf_counter()

    if session is None:
        session = boto3.Session(
            region_name=primary_region,
        )

    sts = session.client(
        "sts",
        region_name=primary_region,
    )

    identity = sts.get_caller_identity()

    account_id = identity["Account"]

    logger.info(
        "Starting inventory orchestration: %s",
        PROJECT_NAME,
    )

    logger.info(
        "AWS account: %s",
        account_id,
    )

    regions = get_scan_regions(
        session=session,
        primary_region=primary_region,
    )

    logger.info(
        "Selected regional scan scope: %s",
        ", ".join(regions),
    )

    regional_inventory, regional_scan_results = collect_regional_inventory(
        session=session,
        regions=regions,
    )

    global_inventory, global_scan_results = collect_global_inventory(
        session=session,
        primary_region=primary_region,
    )

    inventory = regional_inventory + global_inventory

    scan_results = regional_scan_results + global_scan_results

    scan_summary = summarize_scan_results(scan_results)

    scan_coverage = summarize_scan_coverage(scan_results)

    resource_distribution = summarize_resource_distribution(inventory)

    duration = round(
        perf_counter() - start_time,
        3,
    )

    result = {
        "project_name": PROJECT_NAME,
        "account_id": account_id,
        "primary_region": primary_region,
        "selected_regions": regions,
        "selected_region_count": len(regions),
        "started_at": started_at,
        "completed_at": datetime.now(UTC).isoformat(),
        "duration_seconds": duration,
        "total_resources": len(inventory),
        "scan_summary": scan_summary,
        "scan_coverage": scan_coverage,
        "resource_distribution": resource_distribution,
        "scan_results": scan_results,
        "inventory": inventory,
    }

    logger.info(
        "Inventory orchestration completed | "
        "Status: %s | Resources: %s | Duration: %.3fs",
        scan_summary["overall_status"],
        len(inventory),
        duration,
    )

    return result
