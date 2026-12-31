"""Secure artifact transport for controlled Terraform deployments."""

import base64
import hashlib
import json
import re
import subprocess
from pathlib import Path

ARTIFACT_NAMES = frozenset(
    {
        "deployment.tfplan",
        "blackarrow-inventory.zip",
        "deployment-manifest.json",
    }
)

REGION = "us-east-1"
ENCRYPTION = "AES256"
SCHEMA_VERSION = "1.0"


class ArtifactError(Exception):
    """Raised when artifact security validation fails."""


def require(condition, message):
    if not condition:
        raise ArtifactError(message)


def sha256_file(path):
    """Calculate a file's SHA256 digest."""
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checksum_base64(digest):
    """Convert a hexadecimal SHA256 digest into Base64."""
    require(
        isinstance(digest, str) and re.fullmatch(r"[a-f0-9]{64}", digest) is not None,
        "Invalid SHA256 digest",
    )
    return base64.b64encode(bytes.fromhex(digest)).decode("ascii")


def artifact_key(run_id, run_attempt, name):
    """Construct an isolated deployment artifact key."""
    require(
        re.fullmatch(r"[1-9][0-9]*", str(run_id)) is not None,
        "Invalid workflow run ID",
    )
    require(
        re.fullmatch(r"[1-9][0-9]*", str(run_attempt)) is not None,
        "Invalid workflow run attempt",
    )
    require(name in ARTIFACT_NAMES, "Unauthorized artifact name")

    return f"dev/deployments/{run_id}-{run_attempt}/{name}"


def validate_version(version):
    """Require a valid S3 object version identifier."""
    require(
        isinstance(version, str),
        "Invalid artifact version",
    )

    require(
        0 < len(version) <= 1024
        and version.lower() != "null"
        and version == version.strip()
        and all(32 < ord(character) < 127 for character in version),
        "Invalid artifact version",
    )

    return version


class ArtifactStore:
    """Transport artifacts through a private versioned S3 bucket."""

    def __init__(self, bucket, account):
        require(
            isinstance(account, str)
            and re.fullmatch(r"[0-9]{12}", account) is not None,
            "Invalid AWS account",
        )
        require(
            isinstance(bucket, str)
            and re.fullmatch(r"[a-z0-9][a-z0-9-]{1,61}[a-z0-9]", bucket) is not None,
            "Invalid artifact bucket",
        )
        self.bucket = bucket
        self.account = account

    def _aws(self, operation, arguments):
        """Execute an S3 API operation without exposing raw diagnostics."""
        command = [
            "aws",
            "--no-cli-pager",
            "--region",
            REGION,
            "s3api",
            operation,
            "--bucket",
            self.bucket,
            "--expected-bucket-owner",
            self.account,
            "--output",
            "json",
            *arguments,
        ]

        try:
            result = subprocess.run(
                command,
                capture_output=True,
                check=False,
                timeout=180,
            )
        except (OSError, subprocess.TimeoutExpired):
            raise ArtifactError("S3 command execution failed") from None

        require(
            result.returncode == 0,
            f"S3 {operation} failed",
        )

        try:
            metadata = json.loads(result.stdout)
        except (ValueError, UnicodeError):
            raise ArtifactError("Invalid S3 response") from None

        require(isinstance(metadata, dict), "Unexpected S3 response")
        return metadata

    def publish(self, path, run_id, run_attempt, name):
        """Publish a new encrypted artifact without overwriting."""
        path = Path(path).resolve()

        require(path.is_file(), "Artifact file missing")
        require(path.stat().st_size > 0, "Artifact file is empty")
        require(path.name == name, "Artifact filename mismatch")

        key = artifact_key(run_id, run_attempt, name)
        digest = sha256_file(path)
        size = path.stat().st_size
        checksum = checksum_base64(digest)

        metadata = self._aws(
            "put-object",
            [
                "--key",
                key,
                "--body",
                str(path),
                "--if-none-match",
                "*",
                "--server-side-encryption",
                ENCRYPTION,
                "--checksum-algorithm",
                "SHA256",
                "--checksum-sha256",
                checksum,
            ],
        )

        version = metadata.get("VersionId")
        validate_version(version)

        require(
            metadata.get("ServerSideEncryption") == ENCRYPTION,
            "Unexpected artifact encryption",
        )
        require(
            metadata.get("ChecksumSHA256") == checksum,
            "S3 upload checksum mismatch",
        )
        require(
            sha256_file(path) == digest,
            "Local artifact changed during publication",
        )

        return {
            "name": name,
            "key": key,
            "version_id": version,
            "sha256": digest,
            "size": size,
        }

    def retrieve(self, destination, record, run_id, run_attempt):
        """Retrieve and verify one exact artifact version."""
        destination = Path(destination)

        require(isinstance(record, dict), "Invalid artifact record")

        name = record.get("name")
        key = artifact_key(run_id, run_attempt, name)
        version = record.get("version_id")
        digest = record.get("sha256")
        size = record.get("size")

        validate_version(version)
        checksum = checksum_base64(digest)

        require(record.get("key") == key, "Artifact key mismatch")
        require(destination.name == name, "Destination name mismatch")
        require(not destination.exists(), "Destination already exists")
        require(
            type(size) is int and size > 0,
            "Invalid artifact size",
        )

        destination.parent.mkdir(parents=True, exist_ok=True)

        try:
            metadata = self._aws(
                "get-object",
                [
                    "--key",
                    key,
                    "--version-id",
                    version,
                    "--checksum-mode",
                    "ENABLED",
                    str(destination.resolve()),
                ],
            )

            require(
                metadata.get("VersionId") == version,
                "Retrieved artifact version mismatch",
            )
            require(
                metadata.get("ServerSideEncryption") == ENCRYPTION,
                "Retrieved artifact encryption mismatch",
            )
            require(
                metadata.get("ContentLength") == size,
                "S3 content length mismatch",
            )
            require(
                metadata.get("ChecksumSHA256") == checksum,
                "S3 download checksum mismatch",
            )
            require(
                destination.stat().st_size == size,
                "Downloaded artifact size mismatch",
            )
            require(
                sha256_file(destination) == digest,
                "Downloaded artifact hash mismatch",
            )

        except (ArtifactError, OSError):
            destination.unlink(missing_ok=True)
            raise

        return destination
