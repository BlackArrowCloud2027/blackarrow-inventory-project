import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from botocore.exceptions import ClientError

from src.utils.reporting import REPORT_FILENAMES
from src.utils.s3_publisher import publish_reports_to_s3


class S3PublisherTests(unittest.TestCase):
    """Validate S3 report publication without live AWS access."""

    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)

        self.report_directory = (
            Path(self.temporary_directory.name) / "20261223T180000000000Z"
        )

        self.report_directory.mkdir()

        self.files = []

        for filename in REPORT_FILENAMES:
            file_path = self.report_directory / filename

            file_path.write_text(
                "{}" if file_path.suffix == ".json" else "test\n",
                encoding="utf-8",
            )

            self.files.append(str(file_path))

        self.report_results = {
            "report_directory": str(self.report_directory),
            "report_count": len(self.files),
            "files": self.files,
        }

        self.bucket = "blackarrow-test-reports"
        self.prefix = "inventory"
        self.s3_client = Mock()

    def publish(self, scan_status="SUCCESS"):
        return publish_reports_to_s3(
            report_results=self.report_results,
            bucket=self.bucket,
            prefix=self.prefix,
            scan_status=scan_status,
            s3_client=self.s3_client,
        )

    def test_successful_publication(self):
        """Verify all reports and the manifest are uploaded."""

        result = self.publish()

        self.assertEqual(
            result["uploaded_report_count"],
            11,
        )

        self.assertEqual(
            self.s3_client.put_object.call_count,
            12,
        )

        self.assertTrue(result["manifest_key"].endswith("_manifest.json"))

    def test_manifest_content(self):
        """Verify the publication manifest."""

        self.publish()

        manifest_call = self.s3_client.put_object.call_args.kwargs

        manifest = json.loads(manifest_call["Body"])

        self.assertEqual(
            manifest["publication_status"],
            "COMPLETE",
        )

        self.assertEqual(
            manifest["inventory_status"],
            "SUCCESS",
        )

        self.assertEqual(manifest["report_count"], 11)
        self.assertEqual(len(manifest["objects"]), 11)

    def test_partial_inventory_publication(self):
        """Verify partial inventory reports can be published."""

        self.publish(scan_status="PARTIAL")

        manifest = json.loads(self.s3_client.put_object.call_args.kwargs["Body"])

        self.assertEqual(
            manifest["inventory_status"],
            "PARTIAL",
        )

    def test_failed_inventory_rejected(self):
        """Verify failed inventory cannot be published."""

        with self.assertRaises(ValueError):
            self.publish(scan_status="FAILED")

        self.s3_client.put_object.assert_not_called()

    def test_missing_bucket(self):
        """Verify missing bucket configuration is rejected."""

        self.bucket = ""

        with self.assertRaises(ValueError):
            self.publish()

        self.s3_client.put_object.assert_not_called()

    def test_incomplete_report_set(self):
        """Verify incomplete report sets are rejected."""

        self.report_results["files"] = self.files[:-1]

        with self.assertRaises(ValueError):
            self.publish()

        self.s3_client.put_object.assert_not_called()

    def test_missing_report_file(self):
        """Verify missing files prevent publication."""

        Path(self.files[0]).unlink()

        with self.assertRaises(ValueError):
            self.publish()

        self.s3_client.put_object.assert_not_called()

    def test_empty_report_file(self):
        """Verify empty report files are rejected."""

        Path(self.files[0]).write_text(
            "",
            encoding="utf-8",
        )

        with self.assertRaises(ValueError):
            self.publish()

        self.s3_client.put_object.assert_not_called()

    def test_invalid_file_location(self):
        """Verify files outside the report directory are rejected."""

        original = Path(self.files[0])

        outside_file = Path(self.temporary_directory.name) / original.name

        outside_file.write_text(
            "test",
            encoding="utf-8",
        )

        self.report_results["files"][0] = str(outside_file)

        with self.assertRaises(ValueError):
            self.publish()

        self.s3_client.put_object.assert_not_called()

    def test_content_types(self):
        """Verify JSON and CSV content types."""

        self.publish()

        for call in self.s3_client.put_object.call_args_list:
            arguments = call.kwargs
            key = arguments["Key"]

            if key.endswith(".json"):
                self.assertEqual(
                    arguments["ContentType"],
                    "application/json",
                )

            elif key.endswith(".csv"):
                self.assertEqual(
                    arguments["ContentType"],
                    "text/csv",
                )

    def test_upload_failure(self):
        """Verify an upload failure prevents manifest publication."""

        error = ClientError(
            {
                "Error": {
                    "Code": "AccessDenied",
                    "Message": "Simulated upload failure",
                }
            },
            "PutObject",
        )

        self.s3_client.put_object.side_effect = [
            {},
            {},
            error,
        ]

        with self.assertRaises(ClientError):
            self.publish()

        self.assertEqual(
            self.s3_client.put_object.call_count,
            3,
        )

        for call in self.s3_client.put_object.call_args_list:
            self.assertFalse(call.kwargs["Key"].endswith("_manifest.json"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
