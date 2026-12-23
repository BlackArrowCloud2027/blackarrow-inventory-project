import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from botocore.exceptions import ClientError, NoCredentialsError

import src.lambda_handler as handler
from src.inventory import (
    summarize_resource_distribution,
    summarize_scan_coverage,
    summarize_scan_results,
)
from src.utils import s3_publisher


def build_inventory_result(status="SUCCESS"):
    """Build a synthetic multi-region inventory result."""

    regions = [
        "us-east-1",
        "us-east-2",
        "us-west-2",
    ]

    timestamp = "2026-12-23T18:00:00+00:00"
    scan_results = []

    def create_scan(service, region, scope):
        return {
            "service": service,
            "region": region,
            "scope": scope,
            "status": "SUCCESS",
            "resource_count": 0,
            "started_at": timestamp,
            "completed_at": timestamp,
            "duration_seconds": 0.1,
            "error": None,
        }

    for region in regions:
        for service in ("EC2", "EBS", "RDS"):
            scan_results.append(
                create_scan(
                    service,
                    region,
                    "regional",
                )
            )

    scan_results.append(
        create_scan(
            "S3",
            "us-east-1",
            "account-wide",
        )
    )

    failed_scans = []

    if status == "PARTIAL":
        failed_scans = [scan_results[4]]

    elif status == "FAILED":
        failed_scans = scan_results

    for scan in failed_scans:
        scan["status"] = "FAILED"

        scan["error"] = {
            "error_type": "ClientError",
            "error_code": "AccessDenied",
            "message": "Simulated collector failure",
        }

    inventory = []

    return {
        "project_name": "blackarrow-inventory-project",
        "account_id": "123456789012",
        "primary_region": "us-east-1",
        "selected_regions": regions,
        "selected_region_count": len(regions),
        "started_at": timestamp,
        "completed_at": timestamp,
        "duration_seconds": 1.0,
        "total_resources": len(inventory),
        "scan_summary": summarize_scan_results(scan_results),
        "scan_coverage": summarize_scan_coverage(scan_results),
        "resource_distribution": (summarize_resource_distribution(inventory)),
        "scan_results": scan_results,
        "inventory": inventory,
    }


class LambdaHandlerTests(unittest.TestCase):
    """Validate Lambda execution without live AWS access."""

    def setUp(self):
        temporary_directory = tempfile.TemporaryDirectory()

        self.addCleanup(temporary_directory.cleanup)

        self.report_root = Path(temporary_directory.name)

        self.context = SimpleNamespace(aws_request_id="lambda-test-request-001")

        self.bucket = "blackarrow-test-reports"

        self.objects = {}

        self.s3_client = Mock()

        self.s3_client.put_object.side_effect = self.capture_object

        self.enterContext(
            patch.object(
                handler,
                "REPORT_BUCKET",
                self.bucket,
            )
        )

        self.enterContext(
            patch.object(
                handler,
                "REPORT_PREFIX",
                "inventory",
            )
        )

        self.enterContext(
            patch.object(
                handler,
                "LAMBDA_REPORT_DIRECTORY",
                str(self.report_root),
            )
        )

        self.inventory_mock = self.enterContext(
            patch.object(
                handler,
                "run_inventory",
                return_value=build_inventory_result(),
            )
        )

        self.enterContext(
            patch.object(
                s3_publisher.boto3,
                "client",
                return_value=self.s3_client,
            )
        )

    def capture_object(self, **kwargs):
        """Capture uploaded objects in memory."""

        body = kwargs["Body"]

        if hasattr(body, "read"):
            body = body.read()

        if isinstance(body, str):
            body = body.encode("utf-8")

        self.objects[kwargs["Key"]] = body

        return {
            "ResponseMetadata": {
                "HTTPStatusCode": 200,
            }
        }

    def invoke(self):
        """Invoke the Lambda handler locally."""

        return handler.lambda_handler(
            {},
            self.context,
        )

    def assert_temporary_storage_clean(self):
        """Verify temporary report files were removed."""

        self.assertEqual(
            list(self.report_root.iterdir()),
            [],
        )

    def test_successful_execution(self):
        """Verify successful end-to-end execution."""

        response = self.invoke()

        self.assertEqual(response["status"], "SUCCESS")
        self.assertEqual(response["schema_version"], "1.1")

        self.assertEqual(response["total_scans"], 10)
        self.assertEqual(response["successful_scans"], 10)
        self.assertEqual(response["failed_scans"], 0)

        self.assertEqual(
            response["scan_success_percentage"],
            100.0,
        )

        self.assertEqual(
            response["reports_generated"],
            11,
        )

        self.assertEqual(
            response["request_id"],
            self.context.aws_request_id,
        )

        self.assertEqual(
            response["report_bucket"],
            self.bucket,
        )

        self.assertEqual(
            self.s3_client.put_object.call_count,
            12,
        )

        self.assert_temporary_storage_clean()

    def test_publication_manifest(self):
        """Verify manifest content and publication order."""

        response = self.invoke()

        manifest_key = response["manifest_key"]

        manifest = json.loads(self.objects[manifest_key])

        self.assertEqual(
            manifest["publication_status"],
            "COMPLETE",
        )

        self.assertEqual(
            manifest["inventory_status"],
            "SUCCESS",
        )

        self.assertEqual(manifest["report_count"], 11)

        uploaded_keys = list(self.objects)

        self.assertEqual(
            uploaded_keys[-1],
            manifest_key,
        )

        self.assertEqual(
            set(manifest["objects"]),
            set(uploaded_keys[:-1]),
        )

    def test_partial_execution(self):
        """Verify partial inventories are published."""

        self.inventory_mock.return_value = build_inventory_result("PARTIAL")

        response = self.invoke()

        self.assertEqual(response["status"], "PARTIAL")

        self.assertEqual(response["successful_scans"], 9)
        self.assertEqual(response["failed_scans"], 1)

        self.assertEqual(
            response["scan_success_percentage"],
            90.0,
        )

        self.assertEqual(
            response["reports_generated"],
            11,
        )

        manifest = json.loads(self.objects[response["manifest_key"]])

        self.assertEqual(
            manifest["inventory_status"],
            "PARTIAL",
        )

        self.assert_temporary_storage_clean()

    def test_complete_inventory_failure(self):
        """Verify failed inventories are not published."""

        self.inventory_mock.return_value = build_inventory_result("FAILED")

        with self.assertRaises(RuntimeError):
            self.invoke()

        self.s3_client.put_object.assert_not_called()

        self.assert_temporary_storage_clean()

    def test_missing_report_bucket(self):
        """Verify invalid configuration fails early."""

        with (
            patch.object(
                handler,
                "REPORT_BUCKET",
                "",
            ),
            self.assertRaises(ValueError),
        ):
            self.invoke()

        self.inventory_mock.assert_not_called()

        self.s3_client.put_object.assert_not_called()

    def test_authentication_failure(self):
        """Verify credential failures propagate."""

        self.inventory_mock.side_effect = NoCredentialsError()

        with self.assertRaises(NoCredentialsError):
            self.invoke()

        self.s3_client.put_object.assert_not_called()

    def test_analysis_failure(self):
        """Verify analysis failures prevent publication."""

        with (
            patch.object(
                handler,
                "analyze_inventory",
                side_effect=RuntimeError("Simulated analysis failure"),
            ),
            self.assertRaises(RuntimeError),
        ):
            self.invoke()

        self.s3_client.put_object.assert_not_called()

        self.assert_temporary_storage_clean()

    def test_report_generation_failure(self):
        """Verify reporting failures clean temporary storage."""

        with (
            patch.object(
                handler,
                "generate_reports",
                side_effect=RuntimeError("Simulated report generation failure"),
            ),
            self.assertRaises(RuntimeError),
        ):
            self.invoke()

        self.s3_client.put_object.assert_not_called()

        self.assert_temporary_storage_clean()

    def test_s3_upload_failure(self):
        """Verify failed uploads do not publish a manifest."""

        def fail_third_upload(**kwargs):
            if self.s3_client.put_object.call_count == 3:
                raise ClientError(
                    {
                        "Error": {
                            "Code": "AccessDenied",
                            "Message": "Simulated upload failure",
                        }
                    },
                    "PutObject",
                )

            return self.capture_object(**kwargs)

        self.s3_client.put_object.side_effect = fail_third_upload

        with self.assertRaises(ClientError):
            self.invoke()

        self.assertEqual(
            self.s3_client.put_object.call_count,
            3,
        )

        self.assertFalse(any(key.endswith("_manifest.json") for key in self.objects))

        self.assert_temporary_storage_clean()

    def test_manifest_upload_failure(self):
        """Verify manifest publication failures propagate."""

        def fail_manifest(**kwargs):
            if kwargs["Key"].endswith("_manifest.json"):
                raise ClientError(
                    {
                        "Error": {
                            "Code": "AccessDenied",
                            "Message": "Manifest upload failed",
                        }
                    },
                    "PutObject",
                )

            return self.capture_object(**kwargs)

        self.s3_client.put_object.side_effect = fail_manifest

        with self.assertRaises(ClientError):
            self.invoke()

        self.assertEqual(len(self.objects), 11)

        self.assertFalse(any(key.endswith("_manifest.json") for key in self.objects))

        self.assert_temporary_storage_clean()

    def test_multiple_invocations(self):
        """Verify repeated invocations use isolated storage."""

        first = self.invoke()

        self.context.aws_request_id = "lambda-test-request-002"

        second = self.invoke()

        self.assertNotEqual(
            first["report_prefix"],
            second["report_prefix"],
        )

        self.assertNotEqual(
            first["request_id"],
            second["request_id"],
        )

        self.assertEqual(
            self.s3_client.put_object.call_count,
            24,
        )

        self.assertEqual(len(self.objects), 24)

        self.assert_temporary_storage_clean()


if __name__ == "__main__":
    unittest.main(verbosity=2)
