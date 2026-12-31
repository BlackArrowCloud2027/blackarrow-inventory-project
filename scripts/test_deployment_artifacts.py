"""Security tests for controlled deployment artifact transport."""

import copy
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deployment_artifacts import (
    ArtifactError,
    ArtifactStore,
    artifact_key,
    checksum_base64,
    sha256_file,
    validate_version,
)

ACCOUNT = "123456789012"
BUCKET = "blackarrow-test-artifacts"
RUN_ID = "123456789"
RUN_ATTEMPT = "1"
NAME = "deployment.tfplan"
VERSION = "test-version-001"
CONTENT = b"synthetic Terraform deployment plan"


class ArtifactTests(unittest.TestCase):
    """Validate artifact publication and retrieval security."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.source = self.root / NAME
        self.source.write_bytes(CONTENT)

        self.destination = self.root / "download" / NAME
        self.store = ArtifactStore(BUCKET, ACCOUNT)

        self.digest = hashlib.sha256(CONTENT).hexdigest()
        self.checksum = checksum_base64(self.digest)

        self.record = {
            "name": NAME,
            "key": artifact_key(RUN_ID, RUN_ATTEMPT, NAME),
            "version_id": VERSION,
            "sha256": self.digest,
            "size": len(CONTENT),
        }

        self.upload_response = {
            "VersionId": VERSION,
            "ServerSideEncryption": "AES256",
            "ChecksumSHA256": self.checksum,
        }

        self.download_response = {
            **self.upload_response,
            "ContentLength": len(CONTENT),
        }

    def publish(self):
        return self.store.publish(self.source, RUN_ID, RUN_ATTEMPT, NAME)

    def retrieve(self):
        return self.store.retrieve(
            self.destination,
            self.record,
            RUN_ID,
            RUN_ATTEMPT,
        )

    def mock_download(self, operation, arguments):
        self.assertEqual(operation, "get-object")
        Path(arguments[-1]).write_bytes(CONTENT)
        return copy.deepcopy(self.download_response)

    def test_valid_artifact_key(self):
        self.assertEqual(
            artifact_key(RUN_ID, RUN_ATTEMPT, NAME),
            "dev/deployments/123456789-1/deployment.tfplan",
        )

    def test_invalid_artifact_name(self):
        with self.assertRaises(ArtifactError):
            artifact_key(RUN_ID, RUN_ATTEMPT, "unauthorized.json")

    def test_path_traversal(self):
        with self.assertRaises(ArtifactError):
            artifact_key(RUN_ID, RUN_ATTEMPT, "../deployment.tfplan")

    def test_invalid_run_id(self):
        with self.assertRaises(ArtifactError):
            artifact_key("../123", RUN_ATTEMPT, NAME)

    def test_invalid_run_attempt(self):
        with self.assertRaises(ArtifactError):
            artifact_key(RUN_ID, "0", NAME)

    def test_invalid_account(self):
        with self.assertRaises(ArtifactError):
            ArtifactStore(BUCKET, "invalid")

    def test_invalid_bucket(self):
        with self.assertRaises(ArtifactError):
            ArtifactStore("../invalid", ACCOUNT)

    def test_missing_version(self):
        for version in (None, "", "null", " ", "\n"):
            with self.subTest(version=version), self.assertRaises(ArtifactError):
                validate_version(version)

    def test_invalid_digest(self):
        with self.assertRaises(ArtifactError):
            checksum_base64("invalid")

    def test_file_hash(self):
        self.assertEqual(sha256_file(self.source), self.digest)

    def test_successful_publication(self):
        with patch.object(
            self.store, "_aws", return_value=self.upload_response
        ) as mocked:
            result = self.publish()

        self.assertEqual(result, self.record)

        operation, arguments = mocked.call_args.args

        self.assertEqual(operation, "put-object")
        self.assertEqual(
            arguments[arguments.index("--if-none-match") + 1],
            "*",
        )
        self.assertEqual(
            arguments[arguments.index("--server-side-encryption") + 1],
            "AES256",
        )
        self.assertEqual(
            arguments[arguments.index("--checksum-sha256") + 1],
            self.checksum,
        )

    def test_upload_wrong_encryption(self):
        self.upload_response["ServerSideEncryption"] = "aws:kms"

        with (
            patch.object(self.store, "_aws", return_value=self.upload_response),
            self.assertRaises(ArtifactError),
        ):
            self.publish()

    def test_upload_wrong_checksum(self):
        self.upload_response["ChecksumSHA256"] = "incorrect"

        with (
            patch.object(self.store, "_aws", return_value=self.upload_response),
            self.assertRaises(ArtifactError),
        ):
            self.publish()

    def test_upload_missing_version(self):
        del self.upload_response["VersionId"]

        with (
            patch.object(self.store, "_aws", return_value=self.upload_response),
            self.assertRaises(ArtifactError),
        ):
            self.publish()

    def test_missing_source(self):
        self.source.unlink()

        with self.assertRaises(ArtifactError):
            self.publish()

    def test_empty_source(self):
        self.source.write_bytes(b"")

        with self.assertRaises(ArtifactError):
            self.publish()

    def test_source_changed_during_upload(self):
        def modified_upload(operation, arguments):
            self.source.write_bytes(b"changed content")
            return self.upload_response

        with (
            patch.object(self.store, "_aws", side_effect=modified_upload),
            self.assertRaises(ArtifactError),
        ):
            self.publish()

    def test_successful_retrieval(self):
        with patch.object(self.store, "_aws", side_effect=self.mock_download) as mocked:
            result = self.retrieve()

        self.assertEqual(result, self.destination)
        self.assertEqual(result.read_bytes(), CONTENT)

        operation, arguments = mocked.call_args.args

        self.assertEqual(operation, "get-object")
        self.assertEqual(
            arguments[arguments.index("--version-id") + 1],
            VERSION,
        )
        self.assertEqual(
            arguments[arguments.index("--checksum-mode") + 1],
            "ENABLED",
        )

    def test_wrong_download_version(self):
        self.download_response["VersionId"] = "wrong-version"

        with (
            patch.object(self.store, "_aws", side_effect=self.mock_download),
            self.assertRaises(ArtifactError),
        ):
            self.retrieve()

        self.assertFalse(self.destination.exists())

    def test_wrong_download_encryption(self):
        self.download_response["ServerSideEncryption"] = "aws:kms"

        with (
            patch.object(self.store, "_aws", side_effect=self.mock_download),
            self.assertRaises(ArtifactError),
        ):
            self.retrieve()

        self.assertFalse(self.destination.exists())

    def test_wrong_download_checksum(self):
        self.download_response["ChecksumSHA256"] = "incorrect"

        with (
            patch.object(self.store, "_aws", side_effect=self.mock_download),
            self.assertRaises(ArtifactError),
        ):
            self.retrieve()

        self.assertFalse(self.destination.exists())

    def test_wrong_content_length(self):
        self.download_response["ContentLength"] = 999

        with (
            patch.object(self.store, "_aws", side_effect=self.mock_download),
            self.assertRaises(ArtifactError),
        ):
            self.retrieve()

        self.assertFalse(self.destination.exists())

    def test_wrong_downloaded_hash(self):
        def corrupt_download(operation, arguments):
            Path(arguments[-1]).write_bytes(b"X" * len(CONTENT))
            return self.download_response

        with (
            patch.object(self.store, "_aws", side_effect=corrupt_download),
            self.assertRaises(ArtifactError),
        ):
            self.retrieve()

        self.assertFalse(self.destination.exists())

    def test_wrong_downloaded_size(self):
        def truncated_download(operation, arguments):
            Path(arguments[-1]).write_bytes(b"short")
            return self.download_response

        with (
            patch.object(self.store, "_aws", side_effect=truncated_download),
            self.assertRaises(ArtifactError),
        ):
            self.retrieve()

        self.assertFalse(self.destination.exists())

    def test_wrong_artifact_key(self):
        self.record["key"] = "unauthorized/key"

        with self.assertRaises(ArtifactError):
            self.retrieve()

    def test_existing_destination(self):
        self.destination.parent.mkdir()
        self.destination.write_bytes(b"existing")

        with self.assertRaises(ArtifactError):
            self.retrieve()

        self.assertEqual(self.destination.read_bytes(), b"existing")

    def test_s3_operation_failure(self):
        result = subprocess.CompletedProcess(
            args=[],
            returncode=1,
            stdout=b"",
            stderr=b"synthetic authorization failure",
        )

        with (
            patch(
                "deployment_artifacts.subprocess.run",
                return_value=result,
            ),
            self.assertRaises(ArtifactError),
        ):
            self.publish()

    def test_invalid_s3_response(self):
        result = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=b"invalid JSON",
            stderr=b"",
        )

        with (
            patch(
                "deployment_artifacts.subprocess.run",
                return_value=result,
            ),
            self.assertRaises(ArtifactError),
        ):
            self.publish()

    def test_expected_bucket_owner(self):
        result = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps(self.upload_response).encode(),
            stderr=b"",
        )

        with patch(
            "deployment_artifacts.subprocess.run",
            return_value=result,
        ) as mocked:
            self.publish()

        command = mocked.call_args.args[0]

        self.assertEqual(
            command[command.index("--expected-bucket-owner") + 1],
            ACCOUNT,
        )

    def test_invalid_version_characters(self):
        versions = (
            " version",
            "version ",
            "version\ninjection",
            "version\r",
            "version\t",
            "version\x7f",
            "version\x00",
            "NULL",
            "x" * 1025,
        )

        for version in versions:
            with (
                self.subTest(version=version),
                self.assertRaises(ArtifactError),
            ):
                validate_version(version)


if __name__ == "__main__":
    unittest.main(verbosity=2)
