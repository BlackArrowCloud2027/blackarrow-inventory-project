import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from src.analysis.engine import analyze_inventory
from src.utils.reporting import generate_reports


def build_simulated_inventory():
    """Create predictable AWS resources for reporting validation."""

    return [
        {
            "resource_type": "EBS",
            "resource_id": "vol-simulated-001",
            "name": "Simulated-Unattached-Volume",
            "region": "us-east-1",
            "availability_zone": "us-east-1a",
            "volume_type": "gp3",
            "state": "available",
            "size_gb": 100,
            "encrypted": True,
            "attachment_count": 0,
            "attached_instances": [],
            "estimated_monthly_storage_cost_usd": 8.00,
            "environment": "Development",
            "owner": "CloudEngineering",
            "cost_center": "IT-001",
            "tag_compliant": True,
            "missing_tags": [],
            "findings": [
                "Unattached EBS volume - review necessity",
            ],
            "tags": {
                "Name": "Simulated-Unattached-Volume",
                "Environment": "Development",
                "Owner": "CloudEngineering",
                "CostCenter": "IT-001",
            },
        },
        {
            "resource_type": "EC2",
            "resource_id": "i-simulated-001",
            "name": "Simulated-Stopped-Instance",
            "region": "us-east-1",
            "availability_zone": "us-east-1a",
            "instance_type": "t3.micro",
            "state": "stopped",
            "environment": "Development",
            "owner": "",
            "cost_center": "",
            "tag_compliant": False,
            "missing_tags": [
                "Owner",
                "CostCenter",
            ],
            "findings": [
                "Stopped instance - review necessity",
                "Missing required tags",
            ],
            "tags": {
                "Name": "Simulated-Stopped-Instance",
                "Environment": "Development",
            },
        },
    ]


def validate_analysis(analysis):
    """Validate predictable governance and FinOps results."""

    assert analysis["total_resources"] == 2
    assert analysis["total_findings"] == 3

    assert analysis["resource_counts"]["EC2"] == 1
    assert analysis["resource_counts"]["EBS"] == 1

    assert analysis["severity_counts"]["MEDIUM"] == 3
    assert analysis["severity_counts"]["HIGH"] == 0
    assert analysis["severity_counts"]["CRITICAL"] == 0

    compliance = analysis["tag_compliance"]

    assert compliance["compliant_resources"] == 1
    assert compliance["noncompliant_resources"] == 1
    assert compliance["unknown_resources"] == 0
    assert compliance["compliance_percentage"] == 50.0
    assert compliance["assessment_coverage_percentage"] == 100.0

    assert compliance["missing_tag_counts"]["Owner"] == 1
    assert compliance["missing_tag_counts"]["CostCenter"] == 1

    finops = analysis["finops"]

    assert finops["estimated_monthly_ebs_storage_cost_usd"] == 8.0
    assert finops["estimated_monthly_savings_usd"] == 8.0
    assert finops["estimated_annual_savings_usd"] == 96.0
    assert finops["opportunity_count"] == 1
    assert finops["unpriced_ebs_volumes"] == 0


def validate_reports(report_results):
    """Validate report existence, structure and contents."""

    expected_files = {
        "resource_inventory.json",
        "resource_inventory.csv",
        "governance_analysis.json",
        "prioritized_findings.csv",
        "finops_opportunities.csv",
        "tag_compliance.csv",
        "executive_summary.json",
    }

    report_directory = Path(report_results["report_directory"])

    assert report_results["report_count"] == 7

    actual_files = {file.name for file in report_directory.iterdir() if file.is_file()}

    assert actual_files == expected_files

    for filename in expected_files:
        report_file = report_directory / filename

        assert report_file.exists()
        assert report_file.stat().st_size > 0

    # Validate raw JSON inventory.
    with (report_directory / "resource_inventory.json").open(encoding="utf-8") as file:
        inventory = json.load(file)

    assert len(inventory) == 2

    # Validate governance analysis.
    with (report_directory / "governance_analysis.json").open(encoding="utf-8") as file:
        governance = json.load(file)

    validate_analysis(governance)

    # Validate executive summary.
    with (report_directory / "executive_summary.json").open(encoding="utf-8") as file:
        summary = json.load(file)

    assert summary["total_resources"] == 2
    assert summary["total_findings"] == 3
    assert summary["tag_compliance"]["compliance_percentage"] == 50.0

    assert summary["finops_summary"]["estimated_monthly_savings_usd"] == 8.0

    # Validate CSV report row counts.
    expected_csv_rows = {
        "resource_inventory.csv": 2,
        "prioritized_findings.csv": 3,
        "finops_opportunities.csv": 1,
        "tag_compliance.csv": 2,
    }

    for filename, expected_count in expected_csv_rows.items():
        with (report_directory / filename).open(
            encoding="utf-8-sig",
            newline="",
        ) as file:
            rows = list(csv.DictReader(file))

        assert len(rows) == expected_count, (
            f"{filename}: expected {expected_count} rows, received {len(rows)}"
        )


def main():
    inventory = build_simulated_inventory()

    analysis = analyze_inventory(inventory)

    validate_analysis(analysis)

    with TemporaryDirectory() as temporary_directory:
        report_results = generate_reports(
            inventory,
            analysis,
            base_directory=temporary_directory,
        )

        validate_reports(report_results)

        print("=" * 70)
        print("BLACK ARROW CLOUD - REPORTING VALIDATION")
        print("=" * 70)
        print("Reporting validation successful.")
        print(f"Reports generated: {report_results['report_count']}")
        print(f"Resources validated: {analysis['total_resources']}")
        print(f"Findings validated: {analysis['total_findings']}")
        print("Tag compliance: 50%")
        print("Assessment coverage: 100%")
        print("Estimated monthly savings: $8.00")
        print("Estimated annual savings: $96.00")
        print("=" * 70)


if __name__ == "__main__":
    main()
