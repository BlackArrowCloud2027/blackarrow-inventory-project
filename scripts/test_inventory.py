import unittest
from unittest.mock import Mock, patch

from botocore.exceptions import ClientError, EndpointConnectionError

from src.inventory import (
    execute_collector,
    run_inventory,
    summarize_scan_coverage,
    summarize_scan_results,
)

TEST_REGIONS = [
    "us-east-1",
    "us-east-2",
    "us-west-2",
]


def create_mock_session():
    """Create a simulated authenticated AWS session."""

    session = Mock()

    session.client.return_value.get_caller_identity.return_value = {
        "Account": "123456789012",
        "Arn": "arn:aws:iam::123456789012:role/InventoryTestRole",
        "UserId": "SimulatedUser",
    }

    return session


def create_resource(service, region):
    """Create a simulated AWS resource."""

    return {
        "resource_type": service,
        "resource_id": f"test-{service.lower()}-{region}",
        "name": f"Test {service} Resource",
        "region": region,
        "tag_compliant": True,
        "missing_tags": [],
        "findings": [],
    }


def create_client_error(code, operation):
    """Create a simulated AWS API error."""

    return ClientError(
        {
            "Error": {
                "Code": code,
                "Message": f"Simulated AWS error: {code}",
            }
        },
        operation,
    )


def mock_ec2_collector(session, region):
    """Simulate successful EC2 discovery."""

    return [create_resource("EC2", region)]


def mock_ebs_collector(session, region):
    """Simulate an EBS access-denied error."""

    if region == "us-east-2":
        raise create_client_error(
            "UnauthorizedOperation",
            "DescribeVolumes",
        )

    return [create_resource("EBS", region)]


def mock_rds_collector(session, region):
    """Simulate an empty RDS region."""

    if region == "us-west-2":
        return []

    return [create_resource("RDS", region)]


def mock_s3_collector(session, region):
    """Simulate account-wide S3 discovery."""

    return [
        create_resource("S3", "us-east-1"),
        create_resource("S3", "eu-west-1"),
    ]


class InventoryOrchestrationTests(unittest.TestCase):
    """Validate inventory orchestration and failure isolation."""

    def setUp(self):
        self.session = create_mock_session()

    def test_successful_collector(self):
        """Verify successful resource collection."""

        collector = Mock(return_value=[create_resource("EC2", "us-east-1")])

        resources, result = execute_collector(
            collector=collector,
            session=self.session,
            service="EC2",
            region="us-east-1",
        )

        self.assertEqual(len(resources), 1)
        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual(result["resource_count"], 1)
        self.assertIsNone(result["error"])

    def test_successful_empty_scan(self):
        """Verify empty inventory is not a failure."""

        collector = Mock(return_value=[])

        resources, result = execute_collector(
            collector=collector,
            session=self.session,
            service="EC2",
            region="us-east-1",
        )

        self.assertEqual(resources, [])
        self.assertEqual(result["status"], "SUCCESS")
        self.assertEqual(result["resource_count"], 0)
        self.assertIsNone(result["error"])

    def test_access_denied(self):
        """Verify IAM access-denied handling."""

        collector = Mock(
            side_effect=create_client_error(
                "AccessDenied",
                "DescribeInstances",
            )
        )

        resources, result = execute_collector(
            collector=collector,
            session=self.session,
            service="EC2",
            region="us-east-1",
        )

        self.assertEqual(resources, [])
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(
            result["error"]["error_code"],
            "AccessDenied",
        )

    def test_endpoint_failure(self):
        """Verify regional endpoint failure handling."""

        collector = Mock(
            side_effect=EndpointConnectionError(
                endpoint_url=("https://ec2.us-west-2.amazonaws.com")
            )
        )

        resources, result = execute_collector(
            collector=collector,
            session=self.session,
            service="EC2",
            region="us-west-2",
        )

        self.assertEqual(resources, [])
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(
            result["error"]["error_type"],
            "EndpointConnectionError",
        )

    def test_throttling_failure(self):
        """Verify final AWS throttling error handling."""

        collector = Mock(
            side_effect=create_client_error(
                "ThrottlingException",
                "DescribeDBInstances",
            )
        )

        resources, result = execute_collector(
            collector=collector,
            session=self.session,
            service="RDS",
            region="us-east-1",
        )

        self.assertEqual(resources, [])
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(
            result["error"]["error_code"],
            "ThrottlingException",
        )

    def test_unexpected_programming_error(self):
        """Verify programming errors are not suppressed."""

        collector = Mock(side_effect=ValueError("Simulated programming error"))

        with self.assertRaises(ValueError):
            execute_collector(
                collector=collector,
                session=self.session,
                service="EC2",
                region="us-east-1",
            )

    def test_empty_scan_summary(self):
        """Verify empty scan summary behavior."""

        summary = summarize_scan_results([])

        self.assertEqual(
            summary["overall_status"],
            "FAILED",
        )
        self.assertEqual(summary["total_scans"], 0)
        self.assertIsNone(summary["scan_success_percentage"])

    def test_empty_scan_coverage(self):
        """Verify empty coverage results."""

        coverage = summarize_scan_coverage([])

        self.assertEqual(
            coverage["regional_coverage"],
            {},
        )
        self.assertEqual(
            coverage["service_coverage"],
            {},
        )
        self.assertEqual(
            coverage["failed_scan_details"],
            [],
        )
        self.assertEqual(
            coverage["successful_empty_scans"],
            [],
        )

    def test_successful_scan_summary(self):
        """Verify complete scan success."""

        summary = summarize_scan_results(
            [
                {"status": "SUCCESS"},
                {"status": "SUCCESS"},
            ]
        )

        self.assertEqual(
            summary["overall_status"],
            "SUCCESS",
        )
        self.assertEqual(summary["successful_scans"], 2)
        self.assertEqual(summary["failed_scans"], 0)
        self.assertEqual(
            summary["scan_success_percentage"],
            100.0,
        )

    def test_complete_scan_failure(self):
        """Verify complete scan failure summary."""

        summary = summarize_scan_results(
            [
                {"status": "FAILED"},
                {"status": "FAILED"},
                {"status": "FAILED"},
            ]
        )

        self.assertEqual(
            summary["overall_status"],
            "FAILED",
        )
        self.assertEqual(summary["successful_scans"], 0)
        self.assertEqual(summary["failed_scans"], 3)
        self.assertEqual(
            summary["scan_success_percentage"],
            0.0,
        )

    def test_sts_authentication_failure(self):
        """Verify authentication failure stops execution."""

        self.session.client.return_value.get_caller_identity.side_effect = (
            create_client_error(
                "ExpiredToken",
                "GetCallerIdentity",
            )
        )

        with patch("src.inventory.get_scan_regions") as region_mock:
            with self.assertRaises(ClientError):
                run_inventory(session=self.session)

            region_mock.assert_not_called()

    def test_region_discovery_failure(self):
        """Verify region discovery failure stops execution."""

        with (
            patch(
                "src.inventory.get_scan_regions",
                side_effect=create_client_error(
                    "AccessDenied",
                    "DescribeRegions",
                ),
            ),
            patch("src.inventory.collect_ec2_instances") as ec2_mock,
            patch("src.inventory.collect_s3_buckets") as s3_mock,
        ):
            with self.assertRaises(ClientError):
                run_inventory(session=self.session)

            ec2_mock.assert_not_called()
            s3_mock.assert_not_called()

    def test_partial_multi_region_inventory(self):
        """Verify regional failure isolation and coverage."""

        with (
            patch(
                "src.inventory.get_scan_regions",
                return_value=TEST_REGIONS,
            ),
            patch(
                "src.inventory.collect_ec2_instances",
                side_effect=mock_ec2_collector,
            ) as ec2_mock,
            patch(
                "src.inventory.collect_ebs_volumes",
                side_effect=mock_ebs_collector,
            ) as ebs_mock,
            patch(
                "src.inventory.collect_rds_instances",
                side_effect=mock_rds_collector,
            ) as rds_mock,
            patch(
                "src.inventory.collect_s3_buckets",
                side_effect=mock_s3_collector,
            ) as s3_mock,
        ):
            result = run_inventory(
                session=self.session,
                primary_region="us-east-1",
            )

            self.assertEqual(ec2_mock.call_count, 3)
            self.assertEqual(ebs_mock.call_count, 3)
            self.assertEqual(rds_mock.call_count, 3)
            s3_mock.assert_called_once_with(
                self.session,
                "us-east-1",
            )

        summary = result["scan_summary"]
        coverage = result["scan_coverage"]
        distribution = result["resource_distribution"]

        self.assertEqual(
            result["selected_region_count"],
            3,
        )
        self.assertEqual(result["total_resources"], 9)

        self.assertEqual(
            summary["overall_status"],
            "PARTIAL",
        )
        self.assertEqual(summary["total_scans"], 10)
        self.assertEqual(summary["successful_scans"], 9)
        self.assertEqual(summary["failed_scans"], 1)
        self.assertEqual(
            summary["scan_success_percentage"],
            90.0,
        )

        self.assertEqual(
            coverage["regional_coverage"]["us-east-1"]["overall_status"],
            "SUCCESS",
        )

        self.assertEqual(
            coverage["regional_coverage"]["us-east-2"]["overall_status"],
            "PARTIAL",
        )

        self.assertEqual(
            coverage["regional_coverage"]["us-west-2"]["overall_status"],
            "SUCCESS",
        )

        self.assertEqual(
            coverage["service_coverage"]["EBS"]["scan_success_percentage"],
            66.67,
        )

        self.assertEqual(
            coverage["service_coverage"]["S3"]["total_scans"],
            1,
        )

        self.assertEqual(
            len(coverage["failed_scan_details"]),
            1,
        )

        self.assertEqual(
            len(coverage["successful_empty_scans"]),
            1,
        )

        failed_scan = coverage["failed_scan_details"][0]

        self.assertEqual(failed_scan["service"], "EBS")
        self.assertEqual(failed_scan["region"], "us-east-2")
        self.assertEqual(
            failed_scan["error"]["error_code"],
            "UnauthorizedOperation",
        )

        empty_scan = coverage["successful_empty_scans"][0]

        self.assertEqual(empty_scan["service"], "RDS")
        self.assertEqual(empty_scan["region"], "us-west-2")

        self.assertEqual(
            distribution["resources_by_service"],
            {
                "EC2": 3,
                "EBS": 2,
                "RDS": 2,
                "S3": 2,
            },
        )

        self.assertEqual(
            distribution["resources_by_region"],
            {
                "eu-west-1": 1,
                "us-east-1": 4,
                "us-east-2": 2,
                "us-west-2": 2,
            },
        )

        self.assertNotIn(
            "eu-west-1",
            coverage["regional_coverage"],
        )

    def test_complete_inventory_failure(self):
        """Verify orchestration when every collector fails."""

        with (
            patch(
                "src.inventory.get_scan_regions",
                return_value=TEST_REGIONS,
            ),
            patch(
                "src.inventory.collect_ec2_instances",
                side_effect=create_client_error(
                    "AccessDenied",
                    "DescribeInstances",
                ),
            ),
            patch(
                "src.inventory.collect_ebs_volumes",
                side_effect=create_client_error(
                    "AccessDenied",
                    "DescribeVolumes",
                ),
            ),
            patch(
                "src.inventory.collect_rds_instances",
                side_effect=create_client_error(
                    "AccessDenied",
                    "DescribeDBInstances",
                ),
            ),
            patch(
                "src.inventory.collect_s3_buckets",
                side_effect=create_client_error(
                    "AccessDenied",
                    "ListBuckets",
                ),
            ),
        ):
            result = run_inventory(session=self.session)

        summary = result["scan_summary"]

        self.assertEqual(result["inventory"], [])
        self.assertEqual(result["total_resources"], 0)
        self.assertEqual(summary["overall_status"], "FAILED")
        self.assertEqual(summary["total_scans"], 10)
        self.assertEqual(summary["successful_scans"], 0)
        self.assertEqual(summary["failed_scans"], 10)
        self.assertEqual(
            summary["scan_success_percentage"],
            0.0,
        )
        self.assertEqual(
            len(result["scan_coverage"]["failed_scan_details"]),
            10,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
