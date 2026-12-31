"""Verify approved artifacts before a controlled Terraform apply."""

import tempfile
from pathlib import Path

from deployment_artifacts import (
    ArtifactStore,
    artifact_key,
    checksum_base64,
    require,
    sha256_file,
    validate_version,
)
from deployment_manifest import (
    read_manifest,
    validate_manifest,
)
from deployment_package import (
    MAX_ARCHIVE_SIZE,
    PACKAGE_PATH,
    package_hash,
    verify_archive,
)
from deployment_plan import (
    verify_package_unchanged,
    verify_saved_plan,
)
from deployment_runtime import (
    APPLY_ROLE,
    DeploymentRuntime,
)

MAX_MANIFEST_SIZE = 65536
MAX_PLAN_SIZE = 100 * 1024**2


def validate_manifest_reference(record, context):
    """Validate the manifest reference from the planning job."""
    require(
        isinstance(record, dict),
        "Invalid manifest reference",
    )

    require(
        set(record)
        == {
            "name",
            "key",
            "version_id",
            "sha256",
            "size",
        },
        "Unexpected manifest reference fields",
    )

    require(
        record["name"] == "deployment-manifest.json",
        "Unexpected manifest filename",
    )

    expected_key = artifact_key(
        context["run_id"],
        context["run_attempt"],
        "deployment-manifest.json",
    )

    require(
        record["key"] == expected_key,
        "Manifest object key mismatch",
    )

    version = record["version_id"]

    validate_version(version)

    require(
        version == version.strip()
        and all(32 < ord(character) < 127 for character in version),
        "Invalid manifest version characters",
    )

    checksum_base64(record["sha256"])

    require(
        type(record["size"]) is int and 0 < record["size"] <= MAX_MANIFEST_SIZE,
        "Invalid manifest size",
    )


def verify_retrieved_artifact(path, record):
    """Recheck a retrieved artifact against its trusted record."""
    path = Path(path)

    require(
        path.is_file() and not path.is_symlink(),
        "Retrieved artifact missing or invalid",
    )

    require(
        path.stat().st_size == record["size"],
        "Retrieved artifact size mismatch",
    )

    require(
        sha256_file(path) == record["sha256"],
        "Retrieved artifact checksum mismatch",
    )


def retrieve_approved_manifest(
    store,
    context,
    state,
    manifest_reference,
    private_directory,
):
    """Retrieve and validate the exact approved manifest."""
    validate_manifest_reference(
        manifest_reference,
        context,
    )

    manifest_path = Path(private_directory) / "deployment-manifest.json"

    store.retrieve(
        manifest_path,
        manifest_reference,
        context["run_id"],
        context["run_attempt"],
    )

    verify_retrieved_artifact(
        manifest_path,
        manifest_reference,
    )

    manifest = read_manifest(
        manifest_path,
        context,
        state,
    )

    return validate_manifest(
        manifest,
        context,
        state,
    )


def retrieve_approved_artifacts(
    store,
    context,
    records,
    plan_path,
    package,
):
    """Retrieve the exact approved plan and Lambda package."""
    plan_record = records["deployment.tfplan"]
    package_record = records["blackarrow-inventory.zip"]

    require(
        0 < plan_record["size"] <= MAX_PLAN_SIZE,
        "Approved plan exceeds size limit",
    )

    require(
        0 < package_record["size"] <= MAX_ARCHIVE_SIZE,
        "Approved package exceeds size limit",
    )

    store.retrieve(
        plan_path,
        plan_record,
        context["run_id"],
        context["run_attempt"],
    )

    verify_retrieved_artifact(
        plan_path,
        plan_record,
    )

    store.retrieve(
        package,
        package_record,
        context["run_id"],
        context["run_attempt"],
    )

    verify_retrieved_artifact(
        package,
        package_record,
    )

    verify_archive(package)

    expected_hash = checksum_base64(package_record["sha256"])

    require(
        package_hash(package) == expected_hash,
        "Approved Lambda package hash mismatch",
    )

    return expected_hash


def verify_apply_readiness(
    runtime,
    context,
    state,
    records,
    plan_path,
    package,
    expected_hash,
    private_directory,
):
    """Perform final checks without modifying infrastructure."""
    require(
        runtime.execution_context() == context,
        "Deployment source context changed",
    )

    runtime.verify_identity(context)

    verify_retrieved_artifact(
        plan_path,
        records["deployment.tfplan"],
    )

    verify_retrieved_artifact(
        package,
        records["blackarrow-inventory.zip"],
    )

    verify_saved_plan(
        runtime,
        plan_path,
        expected_hash,
    )

    verify_package_unchanged(
        runtime,
        package,
        expected_hash,
    )

    runtime.require_unlocked_state()

    runtime.require_state_unchanged(
        state,
        private_directory,
    )

    verify_retrieved_artifact(
        plan_path,
        records["deployment.tfplan"],
    )

    verify_retrieved_artifact(
        package,
        records["blackarrow-inventory.zip"],
    )


def execute_apply_preflight(
    root,
    account,
    state_bucket,
    artifact_bucket,
    private_parent,
    manifest_reference,
):
    """Verify an approved deployment without applying it."""
    require(
        state_bucket != artifact_bucket,
        "State and artifact buckets must differ",
    )

    runtime = DeploymentRuntime(
        root,
        account,
        state_bucket,
        APPLY_ROLE,
    )

    store = ArtifactStore(
        artifact_bucket,
        account,
    )

    context = runtime.execution_context()

    runtime.verify_identity(context)

    validate_manifest_reference(
        manifest_reference,
        context,
    )

    package = runtime.root / PACKAGE_PATH

    require(
        not package.exists() and not package.is_symlink(),
        "Deployment package already exists",
    )

    try:
        with tempfile.TemporaryDirectory(
            prefix="blackarrow-deploy-apply-",
            dir=private_parent,
        ) as temporary:
            private = Path(temporary)

            runtime.require_unlocked_state()

            state = runtime.state_snapshot(private)

            records = retrieve_approved_manifest(
                store,
                context,
                state,
                manifest_reference,
                private,
            )

            print(
                "PASS: Approved deployment manifest",
                flush=True,
            )

            runtime.initialize_terraform(private)

            runtime.require_state_unchanged(
                state,
                private,
            )

            plan_path = private / "deployment.tfplan"

            expected_hash = retrieve_approved_artifacts(
                store,
                context,
                records,
                plan_path,
                package,
            )

            print(
                "PASS: Approved plan and package integrity",
                flush=True,
            )

            verify_apply_readiness(
                runtime,
                context,
                state,
                records,
                plan_path,
                package,
                expected_hash,
                private,
            )

            print(
                "PASS: Protected apply preflight",
                flush=True,
            )

            print(
                "HOLD: Terraform apply is disabled",
                flush=True,
            )

            return {
                "preflight_passed": True,
                "applied": False,
            }

    finally:
        package.unlink(missing_ok=True)
