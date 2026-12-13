
import csv
import json
import logging
from datetime import UTC, datetime
from pathlib import Path

from src.config import REPORT_DIRECTORY, REPORT_SCHEMA_VERSION

logger = logging.getLogger(__name__)


INVENTORY_FIELDS = [
    "resource_type",
    "resource_id",
    "name",
    "region",
    "availability_zone",
    "state",
    "instance_type",
    "instance_class",
    "engine",
    "volume_type",
    "size_gb",
    "allocated_storage_gb",
    "encrypted",
    "publicly_accessible",
    "public_access_blocked",
    "public_policy",
    "versioning",
    "environment",
    "owner",
    "cost_center",
    "tag_compliant",
    "missing_tags",
    "estimated_monthly_storage_cost_usd",
    "findings",
]


FINDING_FIELDS = [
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
]


FINOPS_FIELDS = [
    "opportunity_id",
    "resource_id",
    "region",
    "recommendation",
    "estimated_monthly_savings_usd",
    "estimated_annual_savings_usd",
]


TAG_FIELDS = [
    "resource_type",
    "resource_id",
    "name",
    "region",
    "environment",
    "owner",
    "cost_center",
    "tag_compliant",
    "missing_tags",
]


def create_report_directory(base_directory=REPORT_DIRECTORY):
    timestamp = datetime.now(UTC).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    report_directory = Path(base_directory) / timestamp

    report_directory.mkdir(
        parents=True,
        exist_ok=False,
    )

    logger.info(
        "Created report directory: %s",
        report_directory,
    )

    return report_directory


def normalize_csv_value(value):
    """Convert structured values into CSV-compatible values."""

    if value is None:
        return ""

    if isinstance(value, (list, dict)):
        value = json.dumps(
            value,
            ensure_ascii=False,
        )

    # Reduce spreadsheet formula injection risk from
    # resource names, tags and other external text.
    if isinstance(value, str):
        if value.lstrip().startswith(
            ("=", "+", "-", "@")
        ) or value.startswith(("\t", "\r", "\n")):
            return "'" + value

    return value


def write_json_report(file_path, data):
    file_path = Path(file_path)

    with file_path.open(
        "w",
        encoding="utf-8",
    ) as report_file:
        json.dump(
            data,
            report_file,
            indent=4,
            ensure_ascii=False,
            allow_nan=False,
        )

    logger.info(
        "Generated JSON report: %s",
        file_path,
    )

    return file_path


def write_csv_report(file_path, records, fieldnames):
    file_path = Path(file_path)

    with file_path.open(
        "w",
        newline="",
        encoding="utf-8-sig",
    ) as report_file:

        writer = csv.DictWriter(
            report_file,
            fieldnames=fieldnames,
        )

        writer.writeheader()

        for record in records:
            normalized_record = {
                field: normalize_csv_value(
                    record.get(field)
                )
                for field in fieldnames
            }

            writer.writerow(normalized_record)

    logger.info(
        "Generated CSV report: %s",
        file_path,
    )

    return file_path


def build_executive_summary(inventory, analysis):
    finops = analysis["finops"]

    return {
        "schema_version": REPORT_SCHEMA_VERSION,
        "generated_at": analysis["generated_at"],
        "project": (
            "Black Arrow AWS Resource Inventory "
            "& FinOps Automation"
        ),
        "total_resources": len(inventory),
        "resource_counts": analysis["resource_counts"],
        "total_findings": analysis["total_findings"],
        "severity_counts": analysis["severity_counts"],
        "category_counts": analysis["category_counts"],
        "tag_compliance": analysis["tag_compliance"],
        "ownership": analysis["ownership"],
        "cost_centers": analysis["cost_centers"],
        "finops_summary": {
            "estimated_monthly_ebs_storage_cost_usd": (
                finops[
                    "estimated_monthly_ebs_storage_cost_usd"
                ]
            ),
            "estimated_monthly_savings_usd": (
                finops["estimated_monthly_savings_usd"]
            ),
            "estimated_annual_savings_usd": (
                finops["estimated_annual_savings_usd"]
            ),
            "opportunity_count": (
                finops["opportunity_count"]
            ),
            "unpriced_ebs_volumes": (
                finops["unpriced_ebs_volumes"]
            ),
            "unpriced_opportunities": (
                finops["unpriced_opportunities"]
            ),
            "estimate_scope": finops["estimate_scope"],
        },
    }


def generate_reports(
    inventory,
    analysis,
    base_directory=REPORT_DIRECTORY,
):
    report_directory = create_report_directory(
        base_directory
    )

    generated_files = []

    # Complete resource inventory
    generated_files.append(
        write_json_report(
            report_directory / "resource_inventory.json",
            inventory,
        )
    )

    # Spreadsheet-compatible inventory
    generated_files.append(
        write_csv_report(
            report_directory / "resource_inventory.csv",
            inventory,
            INVENTORY_FIELDS,
        )
    )

    # Complete centralized governance analysis
    generated_files.append(
        write_json_report(
            report_directory / "governance_analysis.json",
            analysis,
        )
    )

    # Prioritized security and governance findings
    generated_files.append(
        write_csv_report(
            report_directory / "prioritized_findings.csv",
            analysis["findings"],
            FINDING_FIELDS,
        )
    )

    # Financial optimization opportunities
    generated_files.append(
        write_csv_report(
            report_directory / "finops_opportunities.csv",
            analysis["finops"]["opportunities"],
            FINOPS_FIELDS,
        )
    )

    # Resource-level tag compliance
    generated_files.append(
        write_csv_report(
            report_directory / "tag_compliance.csv",
            inventory,
            TAG_FIELDS,
        )
    )

    # Executive management summary
    executive_summary = build_executive_summary(
        inventory,
        analysis,
    )

    generated_files.append(
        write_json_report(
            report_directory / "executive_summary.json",
            executive_summary,
        )
    )

    logger.info(
        "Successfully generated %s reports",
        len(generated_files),
    )

    return {
        "report_directory": str(report_directory),
        "report_count": len(generated_files),
        "files": [
            str(file_path)
            for file_path in generated_files
        ],
    }
