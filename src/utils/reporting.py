import csv
import json
import logging
import shutil
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from src.analysis.integration import attach_regional_analysis
from src.config import (
    PROJECT_NAME,
    REPORT_DIRECTORY,
    REPORT_SCHEMA_VERSION,
)

logger = logging.getLogger(__name__)


REPORT_FILENAMES = (
    "resource_inventory.json",
    "resource_inventory.csv",
    "governance_analysis.json",
    "prioritized_findings.csv",
    "finops_opportunities.csv",
    "tag_compliance.csv",
    "executive_summary.json",
    "regional_analysis.json",
    "regional_summary.csv",
    "scan_coverage.json",
    "scan_coverage.csv",
)


def create_report_directory(base_directory=REPORT_DIRECTORY):
    """Create a timestamped report directory."""

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")

    directory = Path(base_directory) / timestamp

    directory.mkdir(
        parents=True,
        exist_ok=False,
    )

    return directory


def normalize_csv_value(value):
    """Normalize values for safe CSV output."""

    if value is None:
        return ""

    if isinstance(value, (list, dict)):
        return json.dumps(
            value,
            ensure_ascii=False,
        )

    if isinstance(value, str) and (
        value.lstrip().startswith(("=", "+", "-", "@"))
        or value.startswith(("\t", "\r", "\n"))
    ):
        return "'" + value

    return value


def write_json_report(file_path, data):
    """Write a structured JSON report."""

    with Path(file_path).open(
        "w",
        encoding="utf-8",
    ) as file:
        json.dump(
            data,
            file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        )


def write_csv_report(file_path, rows, fieldnames):
    """Write normalized CSV records."""

    with Path(file_path).open(
        "w",
        encoding="utf-8-sig",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=fieldnames,
        )

        writer.writeheader()

        for row in rows:
            writer.writerow(
                {field: normalize_csv_value(row.get(field)) for field in fieldnames}
            )


def get_report_metadata(analysis):
    """Return shared report metadata."""

    scope = analysis.get("assessment_scope", {})

    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "inventory_status": scope.get(
            "inventory_status",
            "UNKNOWN",
        ),
        "all_collectors_succeeded": scope.get(
            "all_collectors_succeeded",
            False,
        ),
    }


def add_csv_metadata(rows, metadata):
    """Attach report metadata to every CSV record."""

    return [
        {
            **row,
            **metadata,
        }
        for row in rows
    ]


def build_executive_summary(inventory, analysis):
    """Build the executive-level assessment summary."""

    finops = analysis["finops"]

    return {
        **get_report_metadata(analysis),
        "generated_at": analysis["generated_at"],
        "project_name": PROJECT_NAME,
        "total_resources": len(inventory),
        "resource_counts": analysis["resource_counts"],
        "total_findings": analysis["total_findings"],
        "severity_counts": analysis["severity_counts"],
        "category_counts": analysis["category_counts"],
        "tag_compliance": analysis["tag_compliance"],
        "ownership": analysis["ownership"],
        "cost_centers": analysis["cost_centers"],
        "assessment_scope": analysis["assessment_scope"],
        "inventory_scan": analysis.get(
            "inventory_scan",
            {},
        ),
        "regional_analysis": analysis["regional_analysis"],
        "finops_summary": {
            key: value for key, value in finops.items() if key != "opportunities"
        },
    }


def build_regional_summary_rows(analysis):
    """Flatten regional analysis for CSV reporting."""

    rows = []

    for region, details in analysis["regional_analysis"].items():
        governance = details["governance"]
        tagging = details["tag_compliance"]
        finops = details["finops"]
        counts = details["resource_counts"]

        coverage = details.get("scan_coverage") or {}

        s3_coverage = details.get("s3_account_wide_coverage") or {}

        rows.append(
            {
                "region": region,
                "selected_for_regional_scan": details["selected_for_regional_scan"],
                "regional_scan_status": details["regional_scan_status"],
                "regional_scan_coverage_percentage": (
                    coverage.get("scan_success_percentage")
                ),
                "s3_account_wide_status": (
                    s3_coverage.get(
                        "overall_status",
                        "UNKNOWN",
                    )
                ),
                "total_resources": details["total_resources"],
                "ec2_resources": counts.get("EC2", 0),
                "ebs_resources": counts.get("EBS", 0),
                "rds_resources": counts.get("RDS", 0),
                "s3_resources": counts.get("S3", 0),
                "total_findings": governance["total_findings"],
                "critical_findings": governance["severity_counts"]["CRITICAL"],
                "high_findings": governance["severity_counts"]["HIGH"],
                "medium_findings": governance["severity_counts"]["MEDIUM"],
                "low_findings": governance["severity_counts"]["LOW"],
                "informational_findings": governance["severity_counts"][
                    "INFORMATIONAL"
                ],
                "compliant_resources": tagging["compliant_resources"],
                "noncompliant_resources": tagging["noncompliant_resources"],
                "unknown_tag_compliance": tagging["unknown_resources"],
                "tag_compliance_percentage": tagging["compliance_percentage"],
                "tag_assessment_coverage_percentage": (
                    tagging["assessment_coverage_percentage"]
                ),
                "estimated_monthly_ebs_storage_cost_usd": (
                    finops["estimated_monthly_ebs_storage_cost_usd"]
                ),
                "estimated_monthly_savings_usd": finops[
                    "estimated_monthly_savings_usd"
                ],
                "estimated_annual_savings_usd": finops["estimated_annual_savings_usd"],
                "opportunity_count": finops["opportunity_count"],
                "unpriced_ebs_volumes": finops["unpriced_ebs_volumes"],
                "unpriced_opportunities": finops["unpriced_opportunities"],
                "pricing_coverage_percentage": finops["pricing_coverage_percentage"],
            }
        )

    return rows


def build_scan_coverage_rows(analysis):
    """Flatten individual collector execution results."""

    scan = analysis.get("inventory_scan", {})

    rows = []

    for result in scan.get("scan_results", []):
        error = result.get("error") or {}

        rows.append(
            {
                "service": result["service"],
                "region": result["region"],
                "scope": result["scope"],
                "status": result["status"],
                "resource_count": (
                    result["resource_count"] if result["status"] == "SUCCESS" else None
                ),
                "started_at": result["started_at"],
                "completed_at": result["completed_at"],
                "duration_seconds": result["duration_seconds"],
                "error_type": error.get("error_type"),
                "error_code": error.get("error_code"),
            }
        )

    return rows


def write_report_set(directory, inventory, analysis):
    """Write all JSON and CSV reports."""

    metadata = get_report_metadata(analysis)

    metadata_fields = list(metadata)

    def write_csv(filename, rows, fields):
        write_csv_report(
            directory / filename,
            add_csv_metadata(rows, metadata),
            metadata_fields + fields,
        )

    write_json_report(
        directory / "resource_inventory.json",
        inventory,
    )

    write_csv(
        "resource_inventory.csv",
        inventory,
        [
            "resource_type",
            "resource_id",
            "name",
            "region",
            "state",
            "environment",
            "owner",
            "cost_center",
            "tag_compliant",
            "missing_tags",
            "findings",
            "tags",
            "estimated_monthly_storage_cost_usd",
        ],
    )

    write_json_report(
        directory / "governance_analysis.json",
        analysis,
    )

    write_csv(
        "prioritized_findings.csv",
        analysis["findings"],
        [
            "finding_id",
            "severity",
            "category",
            "resource_type",
            "resource_id",
            "resource_name",
            "region",
            "owner",
            "message",
            "recommendation",
        ],
    )

    write_csv(
        "finops_opportunities.csv",
        analysis["finops"]["opportunities"],
        [
            "opportunity_id",
            "resource_id",
            "region",
            "recommendation",
            "estimated_monthly_savings_usd",
            "estimated_annual_savings_usd",
        ],
    )

    write_csv(
        "tag_compliance.csv",
        inventory,
        [
            "resource_type",
            "resource_id",
            "name",
            "region",
            "environment",
            "owner",
            "cost_center",
            "tag_compliant",
            "missing_tags",
        ],
    )

    write_json_report(
        directory / "executive_summary.json",
        build_executive_summary(
            inventory,
            analysis,
        ),
    )

    write_json_report(
        directory / "regional_analysis.json",
        {
            **metadata,
            "assessment_scope": analysis["assessment_scope"],
            "regions": analysis["regional_analysis"],
        },
    )

    write_csv(
        "regional_summary.csv",
        build_regional_summary_rows(analysis),
        [
            "region",
            "selected_for_regional_scan",
            "regional_scan_status",
            "regional_scan_coverage_percentage",
            "s3_account_wide_status",
            "total_resources",
            "ec2_resources",
            "ebs_resources",
            "rds_resources",
            "s3_resources",
            "total_findings",
            "critical_findings",
            "high_findings",
            "medium_findings",
            "low_findings",
            "informational_findings",
            "compliant_resources",
            "noncompliant_resources",
            "unknown_tag_compliance",
            "tag_compliance_percentage",
            "tag_assessment_coverage_percentage",
            "estimated_monthly_ebs_storage_cost_usd",
            "estimated_monthly_savings_usd",
            "estimated_annual_savings_usd",
            "opportunity_count",
            "unpriced_ebs_volumes",
            "unpriced_opportunities",
            "pricing_coverage_percentage",
        ],
    )

    write_json_report(
        directory / "scan_coverage.json",
        {
            **metadata,
            "inventory_scan": analysis.get(
                "inventory_scan",
                {},
            ),
        },
    )

    write_csv(
        "scan_coverage.csv",
        build_scan_coverage_rows(analysis),
        [
            "service",
            "region",
            "scope",
            "status",
            "resource_count",
            "started_at",
            "completed_at",
            "duration_seconds",
            "error_type",
            "error_code",
        ],
    )


def generate_reports(
    inventory,
    analysis,
    base_directory=REPORT_DIRECTORY,
):
    """Generate and publish a complete report set."""

    base_path = Path(base_directory)

    base_path.mkdir(
        parents=True,
        exist_ok=True,
    )

    timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")

    final_directory = base_path / timestamp

    staging_directory = Path(
        tempfile.mkdtemp(
            prefix=".staging-",
            dir=base_path,
        )
    )

    analysis = dict(analysis)

    try:
        attach_regional_analysis(
            analysis,
            inventory,
        )

        analysis["schema_version"] = REPORT_SCHEMA_VERSION

        write_report_set(
            staging_directory,
            inventory,
            analysis,
        )

        for filename in REPORT_FILENAMES:
            file_path = staging_directory / filename

            if not file_path.is_file() or file_path.stat().st_size == 0:
                raise RuntimeError(f"Report validation failed: {filename}")

        if final_directory.exists():
            raise FileExistsError(final_directory)

        staging_directory.rename(final_directory)

    except BaseException:
        shutil.rmtree(
            staging_directory,
            ignore_errors=True,
        )

        raise

    logger.info(
        "Published %s reports to %s",
        len(REPORT_FILENAMES),
        final_directory,
    )

    return {
        "report_directory": str(final_directory),
        "report_count": len(REPORT_FILENAMES),
        "files": [str(final_directory / filename) for filename in REPORT_FILENAMES],
    }
