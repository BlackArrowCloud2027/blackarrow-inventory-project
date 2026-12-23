import logging
import tempfile
from pathlib import Path

from src.analysis.engine import analyze_inventory
from src.analysis.integration import attach_regional_analysis
from src.config import (
    LAMBDA_REPORT_DIRECTORY,
    PROJECT_NAME,
    REPORT_BUCKET,
    REPORT_PREFIX,
    REPORT_SCHEMA_VERSION,
)
from src.inventory import run_inventory
from src.utils.reporting import generate_reports
from src.utils.s3_publisher import publish_reports_to_s3

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)


def lambda_handler(event, context):
    """Execute AWS inventory and publish governance reports."""

    request_id = getattr(
        context,
        "aws_request_id",
        "local-execution",
    )

    logger.info(
        "Starting Lambda inventory | Request: %s",
        request_id,
    )

    if not REPORT_BUCKET.strip():
        raise ValueError("REPORT_BUCKET must be configured.")

    try:
        result = run_inventory()

        scan_summary = result["scan_summary"]
        scan_status = scan_summary["overall_status"]

        if scan_status not in {"SUCCESS", "PARTIAL"}:
            raise RuntimeError(
                "Inventory execution failed. Reports will not be published."
            )

        inventory = result["inventory"]

        analysis = analyze_inventory(inventory)

        scan_metadata_fields = (
            "account_id",
            "primary_region",
            "selected_regions",
            "selected_region_count",
            "started_at",
            "completed_at",
            "duration_seconds",
            "scan_summary",
            "scan_coverage",
            "resource_distribution",
            "scan_results",
        )

        analysis["inventory_scan"] = {
            field: result[field] for field in scan_metadata_fields
        }

        attach_regional_analysis(
            analysis,
            inventory,
        )

        base_directory = Path(LAMBDA_REPORT_DIRECTORY)

        base_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        with tempfile.TemporaryDirectory(
            prefix="run-",
            dir=base_directory,
        ) as temporary_directory:
            report_results = generate_reports(
                inventory=inventory,
                analysis=analysis,
                base_directory=temporary_directory,
            )

            publication = publish_reports_to_s3(
                report_results=report_results,
                bucket=REPORT_BUCKET,
                prefix=REPORT_PREFIX,
                scan_status=scan_status,
            )

        response = {
            "project": PROJECT_NAME,
            "request_id": request_id,
            "schema_version": REPORT_SCHEMA_VERSION,
            "status": scan_status,
            "selected_regions": result["selected_regions"],
            "total_resources": result["total_resources"],
            "total_findings": analysis["total_findings"],
            "total_scans": scan_summary["total_scans"],
            "successful_scans": scan_summary["successful_scans"],
            "failed_scans": scan_summary["failed_scans"],
            "scan_success_percentage": scan_summary["scan_success_percentage"],
            "inventory_duration_seconds": result["duration_seconds"],
            "reports_generated": publication["uploaded_report_count"],
            "report_bucket": publication["bucket"],
            "report_prefix": publication["prefix"],
            "manifest_key": publication["manifest_key"],
        }

        if scan_status == "PARTIAL":
            logger.warning("Inventory completed with partial scan coverage.")

        logger.info(
            "Lambda execution completed | Status: %s | Reports: %s",
            scan_status,
            response["reports_generated"],
        )

        return response

    except Exception:
        logger.exception("Lambda inventory execution failed.")
        raise
