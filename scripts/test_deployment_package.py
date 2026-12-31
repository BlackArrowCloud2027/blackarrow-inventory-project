"""Security tests for Lambda deployment package verification."""

import base64
import hashlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from zipfile import BadZipFile, ZipFile

from deployment_artifacts import ArtifactError
from deployment_package import (
    FUNCTION_NAME,
    lambda_arn,
    live_package_hash,
    package_hash,
    retrieve_package,
    state_package_hash,
    validate_download_url,
    validate_package_hash,
    verify_archive,
)

ACCOUNT = "123456789012"
ARN = f"arn:aws:lambda:us-east-1:{ACCOUNT}:function:{FUNCTION_NAME}"
DOWNLOAD_URL = "https://lambda-packages.s3.amazonaws.com/synthetic-package.zip"


class PackageTests(unittest.TestCase):
    """Verify deployment package integrity and identity."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.destination = self.root / "blackarrow-inventory.zip"

        self.runtime = SimpleNamespace(
            account=ACCOUNT,
            root=self.root,
            tf=["terraform"],
            aws=["aws", "--region", "us-east-1"],
        )

        archive = io.BytesIO()

        with ZipFile(archive, "w") as package:
            package.writestr(
                "src/lambda_handler.py",
                "def lambda_handler(event, context): return {}",
            )

        self.content = archive.getvalue()

        self.digest = base64.b64encode(hashlib.sha256(self.content).digest()).decode(
            "ascii"
        )

        self.state = {
            "resources": [
                {
                    "module": "module.lambda",
                    "mode": "managed",
                    "type": "aws_lambda_function",
                    "name": "inventory",
                    "instances": [
                        {
                            "attributes": {
                                "arn": ARN,
                                "source_code_hash": self.digest,
                            }
                        }
                    ],
                }
            ]
        }

        self.metadata = {
            "Configuration": {
                "FunctionArn": ARN,
                "PackageType": "Zip",
                "CodeSha256": self.digest,
                "CodeSize": len(self.content),
            },
            "Code": {"Location": DOWNLOAD_URL},
        }

        self.live_metadata = {
            "FunctionArn": ARN,
            "CodeSha256": self.digest,
        }

    def read_state_hash(self):
        result = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=json.dumps(self.state).encode(),
            stderr=b"",
        )

        with patch(
            "deployment_package.run_command",
            return_value=result,
        ):
            return state_package_hash(self.runtime)

    def download(self, content=None):
        if content is None:
            content = self.content

        with (
            patch(
                "deployment_package.state_package_hash",
                return_value=self.digest,
            ),
            patch(
                "deployment_package.read_json_command",
                return_value=self.metadata,
            ),
            patch(
                "deployment_package.live_package_hash",
                return_value=self.live_metadata["CodeSha256"],
            ),
            patch("deployment_package.build_opener") as opener,
        ):
            opener.return_value.open.return_value = io.BytesIO(content)

            return retrieve_package(
                self.runtime,
                self.destination,
            )

    def assert_download_rejected(self):
        with self.assertRaises(ArtifactError):
            self.download()

        self.assertFalse(self.destination.exists())

    def test_lambda_arn(self):
        self.assertEqual(lambda_arn(self.runtime), ARN)

    def test_valid_package_hash(self):
        validate_package_hash(self.digest)

    def test_invalid_package_hash(self):
        with self.assertRaises(ArtifactError):
            validate_package_hash("invalid")

    def test_wrong_hash_length(self):
        with self.assertRaises(ArtifactError):
            validate_package_hash("YWJj")

    def test_local_package_hash(self):
        self.destination.write_bytes(self.content)

        self.assertEqual(
            package_hash(self.destination),
            self.digest,
        )

    def test_valid_state_hash(self):
        self.assertEqual(
            self.read_state_hash(),
            self.digest,
        )

    def test_missing_lambda_state(self):
        self.state["resources"] = []

        with self.assertRaises(ArtifactError):
            self.read_state_hash()

    def test_duplicate_lambda_state(self):
        self.state["resources"].append(self.state["resources"][0])

        with self.assertRaises(ArtifactError):
            self.read_state_hash()

    def test_wrong_state_lambda_arn(self):
        attributes = self.state["resources"][0]["instances"][0]["attributes"]

        attributes["arn"] = "unauthorized"

        with self.assertRaises(ArtifactError):
            self.read_state_hash()

    def test_missing_state_hash(self):
        attributes = self.state["resources"][0]["instances"][0]["attributes"]

        del attributes["source_code_hash"]

        with self.assertRaises(ArtifactError):
            self.read_state_hash()

    def test_valid_live_hash(self):
        with patch(
            "deployment_package.read_json_command",
            return_value=self.live_metadata,
        ):
            self.assertEqual(
                live_package_hash(self.runtime),
                self.digest,
            )

    def test_wrong_live_lambda_arn(self):
        self.live_metadata["FunctionArn"] = "unauthorized"

        with (
            patch(
                "deployment_package.read_json_command",
                return_value=self.live_metadata,
            ),
            self.assertRaises(ArtifactError),
        ):
            live_package_hash(self.runtime)

    def test_valid_download_url(self):
        validate_download_url(DOWNLOAD_URL)

    def test_unauthorized_download_urls(self):
        urls = (
            "http://example.amazonaws.com/file.zip",
            "https://example.com/file.zip",
            "https://amazonaws.com.example.com/file.zip",
            "https://user@example.amazonaws.com/file.zip",
            "https://example.amazonaws.com:8080/file.zip",
            "https://example.amazonaws.com/file.zip#fragment",
        )

        for url in urls:
            with (
                self.subTest(url=url),
                self.assertRaises(ArtifactError),
            ):
                validate_download_url(url)

    def test_valid_archive(self):
        self.destination.write_bytes(self.content)
        verify_archive(self.destination)

    def test_invalid_archive(self):
        self.destination.write_bytes(b"invalid ZIP")

        with self.assertRaises(BadZipFile):
            verify_archive(self.destination)

    def test_empty_archive(self):
        with ZipFile(self.destination, "w"):
            pass

        with self.assertRaises(ArtifactError):
            verify_archive(self.destination)

    def test_archive_size_limit(self):
        self.destination.write_bytes(self.content)

        with (
            patch(
                "deployment_package.MAX_UNCOMPRESSED_SIZE",
                1,
            ),
            self.assertRaises(ArtifactError),
        ):
            verify_archive(self.destination)

    def test_successful_retrieval(self):
        digest = self.download()

        self.assertEqual(digest, self.digest)
        self.assertEqual(
            self.destination.read_bytes(),
            self.content,
        )

    def test_wrong_package_type(self):
        self.metadata["Configuration"]["PackageType"] = "Image"
        self.assert_download_rejected()

    def test_wrong_package_identity(self):
        self.metadata["Configuration"]["FunctionArn"] = "unauthorized"
        self.assert_download_rejected()

    def test_wrong_metadata_hash(self):
        self.metadata["Configuration"]["CodeSha256"] = "incorrect"
        self.assert_download_rejected()

    def test_invalid_package_size(self):
        self.metadata["Configuration"]["CodeSize"] = 0
        self.assert_download_rejected()

    def test_oversized_package(self):
        self.metadata["Configuration"]["CodeSize"] = 101 * 1024**2
        self.assert_download_rejected()

    def test_unauthorized_package_endpoint(self):
        self.metadata["Code"]["Location"] = "https://example.com/package.zip"
        self.assert_download_rejected()

    def test_existing_destination(self):
        self.destination.write_bytes(b"existing")

        with self.assertRaises(ArtifactError):
            self.download()

        self.assertEqual(
            self.destination.read_bytes(),
            b"existing",
        )

    def test_truncated_download(self):
        with self.assertRaises(ArtifactError):
            self.download(self.content[:-1])

        self.assertFalse(self.destination.exists())

    def test_oversized_download(self):
        with self.assertRaises(ArtifactError):
            self.download(self.content + b"extra")

        self.assertFalse(self.destination.exists())

    def test_corrupted_download(self):
        with self.assertRaises(ArtifactError):
            self.download(b"X" * len(self.content))

        self.assertFalse(self.destination.exists())

    def test_live_code_changed_during_download(self):
        self.live_metadata["CodeSha256"] = "changed"

        self.assert_download_rejected()


if __name__ == "__main__":
    unittest.main(verbosity=2)
