import csv
import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from scripts.test_regional import build_test_inventory
from src.analysis.engine import analyze_inventory
from src.inventory import (
    summarize_scan_coverage,
    summarize_scan_results,
)
from src.utils.reporting import (
    REPORT_FILENAMES,
    generate_reports,
    normalize_csv_value,
)


def create_scan_result(service, region, status, count):
    """Create a simulated collector execution result."""

    error = None

    if status == "FAILED":
        error = {
            "error_type": "ClientError",
            "error_code": "AccessDenied",
            "message": "Simulated access denied",
        }

    return {
        "service": service,
        "region": region,
        "scope": ("account-wide" if service == "S3" else "regional"),
        "status": status,
        "resource_count": count,
        "started_at": "2026-01-01T00:00:00+00:00",
        "completed_at": "2026-01-01T00:00:01+00:00",
        "duration_seconds": 1.0,
        "error": error,
    }


def create_test_analysis(inventory):
    """Build an analysis with partial scan metadata."""

    analysis = analyze_inventory(inventory)

    regions = [
        "us-east-1",
        "us-east-2",
        "us-west-2",
    ]

    scan_results = [
        create_scan_result("EC2", "us-east-1", "SUCCESS", 1),
        create_scan_result("EBS", "us-east-1", "SUCCESS", 1),
        create_scan_result("RDS", "us-east-1", "SUCCESS", 0),
        create_scan_result("EC2", "us-east-2", "SUCCESS", 0),
        create_scan_result("EBS", "us-east-2", "FAILED", 0),
        create_scan_result("RDS", "us-east-2", "SUCCESS", 0),
        create_scan_result("EC2", "us-west-2", "SUCCESS", 0),
        create_scan_result("EBS", "us-west-2", "SUCCESS", 1),
        create_scan_result("RDS", "us-west-2", "SUCCESS", 0),
        create_scan_result("S3", "us-east-1", "SUCCESS", 2),
    ]

    analysis["inventory_scan"] = {
        "account_id": "123456789012",
        "primary_region": "us-east-1",
        "selected_regions": regions,
        "selected_region_count": len(regions),
        "scan_summary": summarize_scan_results(scan_results),
        "scan_coverage": summarize_scan_coverage(scan_results),
        "scan_results": scan_results,
    }

    return analysis


class EnhancedReportingTests(unittest.TestCase):
    """Validate report schema 1.1 and safe publication."""

    def setUp(self):
        self.inventory = build_test_inventory()

        self.analysis = create_test_analysis(self.inventory)

        self.temp_directory = TemporaryDirectory()

        self.addCleanup(self.temp_directory.cleanup)

        self.base_path = Path(self.temp_directory.name)

        self.result = generate_reports(
            self.inventory,
            self.analysis,
            base_directory=self.base_path,
        )

        self.report_directory = Path(self.result["report_directory"])

    def read_json(self, filename):
        """Read a generated JSON report."""

        return json.loads(
            (self.report_directory / filename).read_text(encoding="utf-8")
        )

    def read_csv(self, filename):
        """Read a generated CSV report."""

        with (self.report_directory / filename).open(
            encoding="utf-8-sig",
            newline="",
        ) as file:
            return list(csv.DictReader(file))

    def test_report_count(self):
        """Verify all 11 reports are generated."""

        self.assertEqual(
            self.result["report_count"],
            11,
        )

    def test_report_filenames(self):
        """Verify the published report filenames."""

        actual = {file.name for file in self.report_directory.iterdir()}

        self.assertEqual(
            actual,
            set(REPORT_FILENAMES),
        )

    def test_schema_version(self):
        """Verify schema version consistency."""

        for filename in (
            "executive_summary.json",
            "governance_analysis.json",
            "regional_analysis.json",
            "scan_coverage.json",
        ):
            with self.subTest(filename=filename):
                report = self.read_json(filename)

                self.assertEqual(
                    report["schema_version"],
                    "1.1",
                )

    def test_partial_inventory_indicator(self):
        """Verify incomplete inventory is identified."""

        summary = self.read_json("executive_summary.json")

        self.assertEqual(
            summary["inventory_status"],
            "PARTIAL",
        )

        self.assertFalse(summary["all_collectors_succeeded"])

    def test_csv_metadata(self):
        """Verify metadata across all CSV reports."""

        for filename in REPORT_FILENAMES:
            if not filename.endswith(".csv"):
                continue

            with self.subTest(filename=filename):
                rows = self.read_csv(filename)

                self.assertGreater(len(rows), 0)

                for row in rows:
                    self.assertEqual(
                        row["schema_version"],
                        "1.1",
                    )

                    self.assertEqual(
                        row["inventory_status"],
                        "PARTIAL",
                    )

                    self.assertEqual(
                        row["all_collectors_succeeded"],
                        "False",
                    )

    def test_regional_analysis_report(self):
        """Verify regional JSON reporting."""

        report = self.read_json("regional_analysis.json")

        self.assertEqual(
            len(report["regions"]),
            5,
        )

        self.assertEqual(
            report["regions"]["us-east-2"]["regional_scan_status"],
            "PARTIAL",
        )

    def test_regional_summary_csv(self):
        """Verify regional CSV reporting."""

        rows = self.read_csv("regional_summary.csv")

        self.assertEqual(len(rows), 5)

        regions = {row["region"]: row for row in rows}

        self.assertEqual(
            regions["us-east-1"]["total_resources"],
            "2",
        )

        self.assertEqual(
            regions["us-west-2"]["unpriced_ebs_volumes"],
            "1",
        )

        self.assertEqual(
            regions["us-east-2"]["regional_scan_status"],
            "PARTIAL",
        )

    def test_unscanned_s3_region(self):
        """Verify S3 outside regional scan scope."""

        report = self.read_json("regional_analysis.json")

        europe = report["regions"]["eu-west-1"]

        self.assertFalse(europe["selected_for_regional_scan"])

        self.assertEqual(
            europe["regional_scan_status"],
            "NOT_SCANNED",
        )

        self.assertIsNone(europe["scan_coverage"])

        self.assertEqual(
            europe["s3_account_wide_coverage"]["overall_status"],
            "SUCCESS",
        )

    def test_scan_coverage_json(self):
        """Verify collector execution coverage."""

        report = self.read_json("scan_coverage.json")

        summary = report["inventory_scan"]["scan_summary"]

        self.assertEqual(
            summary["total_scans"],
            10,
        )

        self.assertEqual(
            summary["successful_scans"],
            9,
        )

        self.assertEqual(
            summary["failed_scans"],
            1,
        )

        self.assertEqual(
            summary["scan_success_percentage"],
            90.0,
        )

    def test_scan_coverage_csv(self):
        """Verify failed collector reporting."""

        rows = self.read_csv("scan_coverage.csv")

        self.assertEqual(len(rows), 10)

        failed = [row for row in rows if row["status"] == "FAILED"]

        self.assertEqual(len(failed), 1)

        self.assertEqual(
            failed[0]["service"],
            "EBS",
        )

        self.assertEqual(
            failed[0]["region"],
            "us-east-2",
        )

        self.assertEqual(
            failed[0]["error_code"],
            "AccessDenied",
        )

        self.assertEqual(
            failed[0]["resource_count"],
            "",
        )

    def test_successful_empty_scan(self):
        """Distinguish empty scans from failed scans."""

        rows = self.read_csv("scan_coverage.csv")

        empty = [
            row
            for row in rows
            if row["status"] == "SUCCESS" and row["resource_count"] == "0"
        ]

        self.assertEqual(len(empty), 5)

    def test_finops_reconciliation(self):
        """Verify regional and global FinOps totals."""

        summary = self.read_json("executive_summary.json")

        self.assertEqual(
            summary["finops_summary"]["estimated_monthly_savings_usd"],
            8.0,
        )

        self.assertEqual(
            summary["finops_summary"]["estimated_annual_savings_usd"],
            96.0,
        )

        regional = summary["regional_analysis"]

        monthly_savings = sum(
            region["finops"]["estimated_monthly_savings_usd"]
            for region in regional.values()
        )

        annual_savings = sum(
            region["finops"]["estimated_annual_savings_usd"]
            for region in regional.values()
        )

        self.assertAlmostEqual(
            monthly_savings,
            8.0,
            places=2,
        )

        self.assertAlmostEqual(
            annual_savings,
            96.0,
            places=2,
        )

    def test_missing_scan_metadata(self):
        """Verify missing metadata is not treated as success."""

        analysis = analyze_inventory(self.inventory)

        result = generate_reports(
            self.inventory,
            analysis,
            base_directory=self.base_path,
        )

        path = Path(result["report_directory"]) / "executive_summary.json"

        summary = json.loads(path.read_text(encoding="utf-8"))

        self.assertEqual(
            summary["inventory_status"],
            "UNKNOWN",
        )

        self.assertFalse(summary["all_collectors_succeeded"])

    def test_csv_formula_injection(self):
        """Verify spreadsheet formula injection mitigation."""

        unsafe_values = (
            "=1+1",
            "+1+1",
            "-1+1",
            "@SUM(A1:A2)",
            "  =1+1",
            "\t=1+1",
        )

        for value in unsafe_values:
            with self.subTest(value=value):
                self.assertEqual(
                    normalize_csv_value(value),
                    "'" + value,
                )

        self.assertEqual(
            normalize_csv_value("Normal text"),
            "Normal text",
        )

        self.assertEqual(
            normalize_csv_value(100),
            100,
        )

        self.assertEqual(
            normalize_csv_value(None),
            "",
        )

    def test_staging_directory_cleanup(self):
        """Verify successful publication removes staging."""

        staging = list(self.base_path.glob(".staging-*"))

        self.assertEqual(staging, [])

    def test_failed_publication_cleanup(self):
        """Verify failed writes do not publish partial reports."""

        existing = set(self.base_path.iterdir())

        with (
            patch(
                "src.utils.reporting.write_csv_report",
                side_effect=OSError("Simulated report write failure"),
            ),
            self.assertRaises(OSError),
        ):
            generate_reports(
                self.inventory,
                self.analysis,
                base_directory=self.base_path,
            )

        self.assertEqual(
            set(self.base_path.iterdir()),
            existing,
        )

    def test_empty_inventory_reports(self):
        """Verify empty inventory produces valid reports."""

        analysis = analyze_inventory([])

        result = generate_reports(
            [],
            analysis,
            base_directory=self.base_path,
        )

        self.assertEqual(
            result["report_count"],
            11,
        )

        directory = Path(result["report_directory"])

        inventory = json.loads(
            (directory / "resource_inventory.json").read_text(encoding="utf-8")
        )

        summary = json.loads(
            (directory / "executive_summary.json").read_text(encoding="utf-8")
        )

        self.assertEqual(inventory, [])

        self.assertEqual(
            summary["total_resources"],
            0,
        )

        self.assertEqual(
            summary["total_findings"],
            0,
        )

        self.assertIsNone(summary["tag_compliance"]["compliance_percentage"])

        self.assertEqual(
            summary["inventory_status"],
            "UNKNOWN",
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
