import unittest
from unittest.mock import patch

from botocore.exceptions import ClientError

from src.main import (
    EXIT_FAILURE,
    EXIT_PARTIAL,
    EXIT_SUCCESS,
    main,
)


def create_inventory_result(status):
    """Create a simulated orchestration result."""

    counts = {
        "SUCCESS": (4, 0),
        "PARTIAL": (3, 1),
        "FAILED": (0, 4),
    }

    successful, failed = counts[status]

    return {
        "project_name": "blackarrow-inventory-project",
        "account_id": "123456789012",
        "primary_region": "us-east-1",
        "selected_regions": ["us-east-1"],
        "selected_region_count": 1,
        "started_at": "2026-01-01T00:00:00+00:00",
        "completed_at": "2026-01-01T00:00:01+00:00",
        "duration_seconds": 1.0,
        "total_resources": 0,
        "inventory": [],
        "scan_summary": {
            "overall_status": status,
            "total_scans": 4,
            "successful_scans": successful,
            "failed_scans": failed,
            "scan_success_percentage": (successful / 4 * 100),
        },
        "scan_coverage": {
            "regional_coverage": {},
            "service_coverage": {},
            "failed_scan_details": [],
            "successful_empty_scans": [],
        },
        "resource_distribution": {
            "resources_by_service": {},
            "resources_by_region": {},
        },
        "scan_results": [],
    }


class MainApplicationTests(unittest.TestCase):
    """Validate application lifecycle and exit codes."""

    def setUp(self):
        print_patch = patch("builtins.print")
        print_patch.start()
        self.addCleanup(print_patch.stop)

        self.report_result = {
            "report_directory": "reports/simulated",
            "report_count": 7,
            "files": [],
        }

    def test_successful_application(self):
        """Verify successful execution generates reports."""

        with (
            patch(
                "src.main.run_inventory",
                return_value=create_inventory_result("SUCCESS"),
            ),
            patch(
                "src.main.generate_reports",
                return_value=self.report_result,
            ) as report_mock,
        ):
            exit_code = main()

        self.assertEqual(exit_code, EXIT_SUCCESS)
        report_mock.assert_called_once()

        inventory, analysis = report_mock.call_args.args

        self.assertEqual(inventory, [])
        self.assertEqual(
            analysis["inventory_scan"]["scan_summary"]["overall_status"],
            "SUCCESS",
        )

    def test_partial_application(self):
        """Verify partial results generate reports."""

        with (
            patch(
                "src.main.run_inventory",
                return_value=create_inventory_result("PARTIAL"),
            ),
            patch(
                "src.main.generate_reports",
                return_value=self.report_result,
            ) as report_mock,
        ):
            exit_code = main()

        self.assertEqual(exit_code, EXIT_PARTIAL)
        report_mock.assert_called_once()

        analysis = report_mock.call_args.args[1]

        self.assertEqual(
            analysis["inventory_scan"]["scan_summary"]["overall_status"],
            "PARTIAL",
        )

    def test_failed_application(self):
        """Verify failed inventory does not generate reports."""

        with (
            patch(
                "src.main.run_inventory",
                return_value=create_inventory_result("FAILED"),
            ),
            patch("src.main.analyze_inventory") as analysis_mock,
            patch("src.main.generate_reports") as report_mock,
        ):
            exit_code = main()

        self.assertEqual(exit_code, EXIT_FAILURE)
        analysis_mock.assert_not_called()
        report_mock.assert_not_called()

    def test_authentication_failure(self):
        """Verify authentication failure handling."""

        error = ClientError(
            {
                "Error": {
                    "Code": "ExpiredToken",
                    "Message": "Simulated expired token",
                }
            },
            "GetCallerIdentity",
        )

        with (
            patch(
                "src.main.run_inventory",
                side_effect=error,
            ),
            patch("src.main.generate_reports") as report_mock,
        ):
            exit_code = main()

        self.assertEqual(exit_code, EXIT_FAILURE)
        report_mock.assert_not_called()

    def test_invalid_region_configuration(self):
        """Verify invalid region configuration handling."""

        with (
            patch(
                "src.main.run_inventory",
                side_effect=ValueError("Invalid region configuration"),
            ),
            patch("src.main.generate_reports") as report_mock,
        ):
            exit_code = main()

        self.assertEqual(exit_code, EXIT_FAILURE)
        report_mock.assert_not_called()

    def test_analysis_failure(self):
        """Verify analysis failure handling."""

        with (
            patch(
                "src.main.run_inventory",
                return_value=create_inventory_result("SUCCESS"),
            ),
            patch(
                "src.main.analyze_inventory",
                side_effect=RuntimeError("Simulated analysis failure"),
            ),
            patch("src.main.generate_reports") as report_mock,
        ):
            exit_code = main()

        self.assertEqual(exit_code, EXIT_FAILURE)
        report_mock.assert_not_called()

    def test_reporting_failure(self):
        """Verify report generation failure handling."""

        with (
            patch(
                "src.main.run_inventory",
                return_value=create_inventory_result("SUCCESS"),
            ),
            patch(
                "src.main.generate_reports",
                side_effect=OSError("Simulated disk write failure"),
            ),
        ):
            exit_code = main()

        self.assertEqual(exit_code, EXIT_FAILURE)


if __name__ == "__main__":
    unittest.main(verbosity=2)
