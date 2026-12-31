"""Retrieve and verify the existing Lambda deployment package."""

import base64
import hashlib
import json
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, build_opener
from zipfile import ZipFile

from deployment_artifacts import require
from deployment_runtime import (
    FUNCTION_NAME,
    read_json_command,
    run_command,
)

MAX_ARCHIVE_SIZE = 100 * 1024**2
MAX_UNCOMPRESSED_SIZE = 250 * 1024**2

PACKAGE_PATH = "build/blackarrow-inventory.zip"


class NoRedirect(HTTPRedirectHandler):
    """Prevent redirects from authorized download endpoints."""

    def redirect_request(self, *args, **kwargs):
        return None


def lambda_arn(runtime):
    """Construct the authorized Lambda function ARN."""
    return f"arn:aws:lambda:us-east-1:{runtime.account}:function:{FUNCTION_NAME}"


def package_hash(path):
    """Calculate a Base64-encoded SHA256 package hash."""
    with Path(path).open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").digest()

    return base64.b64encode(digest).decode("ascii")


def validate_package_hash(value):
    """Require a valid SHA256 package digest."""
    require(isinstance(value, str), "Invalid package hash")

    try:
        digest = base64.b64decode(value, validate=True)
    except ValueError:
        require(False, "Invalid package hash")

    require(len(digest) == 32, "Invalid package digest length")


def state_package_hash(runtime):
    """Read the expected Lambda package hash from Terraform state."""
    result = run_command(
        runtime.tf + ["state", "pull"],
        runtime.root,
    )

    state = json.loads(result.stdout)

    require(isinstance(state, dict), "Invalid Terraform state")

    resources = [
        resource
        for resource in state.get("resources", [])
        if resource.get("module") == "module.lambda"
        and resource.get("mode") == "managed"
        and resource.get("type") == "aws_lambda_function"
        and resource.get("name") == "inventory"
    ]

    require(
        len(resources) == 1,
        "Unexpected Lambda resource count",
    )

    instances = resources[0].get("instances", [])

    require(
        len(instances) == 1,
        "Unexpected Lambda instance count",
    )

    attributes = instances[0]["attributes"]

    require(
        attributes.get("arn") == lambda_arn(runtime),
        "Terraform state Lambda identity mismatch",
    )

    digest = attributes.get("source_code_hash")

    validate_package_hash(digest)

    return digest


def live_package_hash(runtime):
    """Read the current Lambda code hash."""
    metadata = read_json_command(
        runtime.aws
        + [
            "lambda",
            "get-function-configuration",
            "--function-name",
            FUNCTION_NAME,
            "--output",
            "json",
        ],
        runtime.root,
    )

    require(
        metadata.get("FunctionArn") == lambda_arn(runtime),
        "Live Lambda identity mismatch",
    )

    digest = metadata.get("CodeSha256")

    validate_package_hash(digest)

    return digest


def validate_download_url(location):
    """Validate the Lambda package download endpoint."""
    require(
        isinstance(location, str),
        "Invalid package download URL",
    )

    parsed = urlsplit(location)

    require(
        parsed.scheme == "https"
        and bool(parsed.hostname)
        and parsed.hostname.endswith(".amazonaws.com")
        and not parsed.username
        and not parsed.password
        and parsed.port in (None, 443)
        and not parsed.fragment,
        "Unauthorized package download endpoint",
    )


def verify_archive(path):
    """Verify ZIP integrity without extracting or executing code."""
    with ZipFile(path) as archive:
        entries = archive.infolist()

        require(bool(entries), "Empty Lambda archive")

        require(
            sum(item.file_size for item in entries) <= MAX_UNCOMPRESSED_SIZE,
            "Lambda archive exceeds size limit",
        )

        names = [item.filename for item in entries]

        require(
            len(names) == len(set(names)),
            "Duplicate Lambda archive entries",
        )

        require(
            archive.testzip() is None,
            "Lambda archive integrity failure",
        )


def retrieve_package(runtime, destination):
    """Download and verify the existing deployed Lambda ZIP."""
    destination = Path(destination)

    require(
        destination.name == "blackarrow-inventory.zip",
        "Unexpected deployment package filename",
    )

    require(
        not destination.exists() and not destination.is_symlink(),
        "Deployment package already exists",
    )

    expected_hash = state_package_hash(runtime)

    metadata = read_json_command(
        runtime.aws
        + [
            "lambda",
            "get-function",
            "--function-name",
            FUNCTION_NAME,
            "--output",
            "json",
        ],
        runtime.root,
    )

    configuration = metadata["Configuration"]

    require(
        configuration.get("FunctionArn") == lambda_arn(runtime),
        "Unexpected Lambda function",
    )

    require(
        configuration.get("PackageType") == "Zip",
        "Unexpected Lambda package type",
    )

    require(
        configuration.get("CodeSha256") == expected_hash,
        "Lambda and Terraform state package hashes differ",
    )

    size = configuration.get("CodeSize")

    require(
        type(size) is int and 0 < size <= MAX_ARCHIVE_SIZE,
        "Invalid Lambda package size",
    )

    location = metadata["Code"]["Location"]

    validate_download_url(location)

    destination.parent.mkdir(parents=True, exist_ok=True)

    digest = hashlib.sha256()
    total = 0
    created = False
    verified = False

    try:
        opener = build_opener(NoRedirect())

        with (
            opener.open(location, timeout=60) as response,
            destination.open("xb") as stream,
        ):
            created = True

            while chunk := response.read(1024 * 1024):
                total += len(chunk)

                require(
                    total <= size,
                    "Package download exceeded expected size",
                )

                digest.update(chunk)
                stream.write(chunk)

        require(total == size, "Package size mismatch")

        actual_hash = base64.b64encode(digest.digest()).decode("ascii")

        require(
            actual_hash == expected_hash,
            "Downloaded package hash mismatch",
        )

        verify_archive(destination)

        require(
            live_package_hash(runtime) == expected_hash,
            "Live Lambda code changed during retrieval",
        )

        verified = True

    finally:
        if created and not verified:
            destination.unlink(missing_ok=True)

    return expected_hash
