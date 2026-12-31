"""Manifest validation for controlled Terraform deployments."""

import json
import re
from pathlib import Path

from deployment_artifacts import (
    REGION,
    SCHEMA_VERSION,
    artifact_key,
    checksum_base64,
    require,
    validate_version,
)
from validate_deployment_plan import (
    TAG_KEY,
    TAG_VALUE,
    TARGET,
    TF_VERSION,
)

REPOSITORY = "BlackArrowCloud2027/blackarrow-inventory-project"
ENVIRONMENT = "dev"
STATE_KEY = "inventory/dev/terraform.tfstate"

REQUIRED_ARTIFACTS = {
    "deployment.tfplan",
    "blackarrow-inventory.zip",
}

AUTHORIZED_CHANGE = {
    "resource": TARGET,
    "action": "update",
    "tag_key": TAG_KEY,
    "tag_value": TAG_VALUE,
}


def validate_context(context):
    """Validate deployment execution identity."""
    require(isinstance(context, dict), "Invalid deployment context")

    require(
        set(context)
        == {
            "repository",
            "commit_sha",
            "run_id",
            "run_attempt",
            "environment",
            "account",
            "region",
            "terraform_version",
        },
        "Unexpected deployment context fields",
    )

    require(
        context["repository"] == REPOSITORY,
        "Unauthorized repository",
    )
    require(
        context["environment"] == ENVIRONMENT,
        "Unauthorized environment",
    )
    require(
        context["region"] == REGION,
        "Unauthorized region",
    )
    require(
        context["terraform_version"] == TF_VERSION,
        "Unexpected Terraform version",
    )

    require(
        isinstance(context["commit_sha"], str)
        and re.fullmatch(r"[a-f0-9]{40}", context["commit_sha"]) is not None,
        "Invalid source commit SHA",
    )

    require(
        isinstance(context["account"], str)
        and re.fullmatch(r"[0-9]{12}", context["account"]) is not None,
        "Invalid AWS account",
    )

    for field in ("run_id", "run_attempt"):
        require(
            isinstance(context[field], str)
            and re.fullmatch(r"[1-9][0-9]*", context[field]) is not None,
            f"Invalid {field}",
        )


def validate_state(state):
    """Validate the recorded Terraform state identity."""
    require(isinstance(state, dict), "Invalid state record")

    require(
        set(state)
        == {
            "key",
            "lineage",
            "serial",
            "version_id",
            "sha256",
        },
        "Unexpected state record fields",
    )

    require(
        state["key"] == STATE_KEY,
        "Unauthorized Terraform state key",
    )

    require(
        isinstance(state["lineage"], str)
        and re.fullmatch(
            r"[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-"
            r"[a-f0-9]{4}-[a-f0-9]{12}",
            state["lineage"],
        )
        is not None,
        "Invalid Terraform state lineage",
    )

    require(
        type(state["serial"]) is int and state["serial"] >= 0,
        "Invalid Terraform state serial",
    )

    validate_version(state["version_id"])
    checksum_base64(state["sha256"])


def validate_artifact(record, context):
    """Validate a manifest artifact record."""
    require(isinstance(record, dict), "Invalid artifact record")

    require(
        set(record)
        == {
            "name",
            "key",
            "version_id",
            "sha256",
            "size",
        },
        "Unexpected artifact record fields",
    )

    name = record["name"]

    require(
        isinstance(name, str) and name in REQUIRED_ARTIFACTS,
        "Unauthorized manifest artifact",
    )

    expected_key = artifact_key(
        context["run_id"],
        context["run_attempt"],
        name,
    )

    require(
        record["key"] == expected_key,
        "Artifact key mismatch",
    )

    validate_version(record["version_id"])
    checksum_base64(record["sha256"])

    require(
        type(record["size"]) is int and record["size"] > 0,
        "Invalid artifact size",
    )


def validate_manifest(manifest, expected_context, expected_state):
    """Validate a manifest against independently trusted values."""
    validate_context(expected_context)
    validate_state(expected_state)

    require(isinstance(manifest, dict), "Invalid manifest")

    require(
        set(manifest)
        == {
            "schema_version",
            "context",
            "state",
            "authorized_change",
            "artifacts",
        },
        "Unexpected manifest fields",
    )

    require(
        manifest["schema_version"] == SCHEMA_VERSION,
        "Unsupported manifest schema",
    )

    validate_context(manifest["context"])

    require(
        manifest["context"] == expected_context,
        "Deployment context mismatch",
    )

    validate_state(manifest["state"])

    require(
        manifest["state"] == expected_state,
        "Terraform state identity mismatch",
    )

    require(
        manifest["authorized_change"] == AUTHORIZED_CHANGE,
        "Unauthorized deployment scope",
    )

    artifacts = manifest["artifacts"]

    require(
        isinstance(artifacts, list) and len(artifacts) == len(REQUIRED_ARTIFACTS),
        "Unexpected artifact count",
    )

    names = set()

    for record in artifacts:
        validate_artifact(record, expected_context)

        require(
            record["name"] not in names,
            "Duplicate artifact record",
        )

        names.add(record["name"])

    require(
        names == REQUIRED_ARTIFACTS,
        "Required deployment artifacts missing",
    )

    return {record["name"]: record.copy() for record in artifacts}


def build_manifest(context, state, artifacts):
    """Build and validate a deployment manifest."""
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "context": context.copy(),
        "state": state.copy(),
        "authorized_change": AUTHORIZED_CHANGE.copy(),
        "artifacts": [record.copy() for record in artifacts],
    }

    validate_manifest(manifest, context, state)
    return manifest


def reject_duplicate_keys(pairs):
    """Reject duplicate JSON object keys."""
    result = {}

    for key, value in pairs:
        require(key not in result, "Duplicate JSON key")
        result[key] = value

    return result


def write_manifest(path, manifest, context, state):
    """Write a validated manifest without overwriting."""
    validate_manifest(manifest, context, state)

    path = Path(path)

    require(
        path.name == "deployment-manifest.json",
        "Invalid manifest filename",
    )

    require(
        not path.exists(),
        "Manifest already exists",
    )

    content = json.dumps(
        manifest,
        indent=2,
        sort_keys=True,
        allow_nan=False,
    )

    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(content + "\n")

    return path


def read_manifest(path, expected_context, expected_state):
    """Read and validate an existing deployment manifest."""
    path = Path(path)

    require(
        path.name == "deployment-manifest.json",
        "Invalid manifest filename",
    )

    require(path.is_file(), "Manifest file missing")

    require(
        0 < path.stat().st_size <= 65536,
        "Invalid manifest file size",
    )

    with path.open("r", encoding="utf-8") as stream:
        manifest = json.load(
            stream,
            object_pairs_hook=reject_duplicate_keys,
        )

    validate_manifest(
        manifest,
        expected_context,
        expected_state,
    )

    return manifest
