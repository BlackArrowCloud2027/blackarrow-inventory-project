"""Generate and publish an authorized Terraform deployment plan."""

import json
import tempfile
from pathlib import Path

from deployment_artifacts import (
    ArtifactStore,
    checksum_base64,
    require,
    sha256_file,
)
from deployment_manifest import (
    build_manifest,
    write_manifest,
)
from deployment_package import (
    PACKAGE_PATH,
    lambda_arn,
    live_package_hash,
    package_hash,
    retrieve_package,
    state_package_hash,
)
from deployment_runtime import (
    PLAN_ROLE,
    DeploymentRuntime,
    run_command,
)
from validate_deployment_plan import (
    TARGET,
    validate_plan,
)


def generate_saved_plan(runtime, plan_path):
    """Generate a locked Terraform plan without applying it."""
    plan_path = Path(plan_path).resolve()

    require(
        not plan_path.exists(),
        "Saved deployment plan already exists",
    )

    run_command(
        runtime.tf + ["validate", "-no-color"],
        runtime.root,
        timeout=180,
    )

    run_command(
        runtime.tf
        + [
            "plan",
            "-input=false",
            "-no-color",
            "-lock=true",
            "-lock-timeout=60s",
            "-refresh=true",
            "-detailed-exitcode",
            "-var=scheduler_enabled=false",
            f"-out={plan_path}",
        ],
        runtime.root,
        accepted=(2,),
        timeout=420,
    )

    require(
        plan_path.is_file() and plan_path.stat().st_size > 0,
        "Terraform saved plan missing or empty",
    )

    return plan_path


def verify_saved_plan(runtime, plan_path, expected_hash):
    """Verify the saved plan and its Lambda package binding."""
    result = run_command(
        runtime.tf
        + [
            "show",
            "-json",
            str(plan_path),
        ],
        runtime.root,
    )

    plan = json.loads(result.stdout)

    validate_plan(plan)

    target = next(
        entry
        for entry in plan["resource_changes"]
        if entry["address"] == TARGET and entry["change"]["actions"] == ["update"]
    )

    before = target["change"]["before"]
    after = target["change"]["after"]

    require(
        before.get("arn") == lambda_arn(runtime)
        and after.get("arn") == lambda_arn(runtime),
        "Saved plan Lambda identity mismatch",
    )

    require(
        before.get("source_code_hash") == expected_hash
        and after.get("source_code_hash") == expected_hash,
        "Saved plan package hash mismatch",
    )

    require(
        before.get("filename") == "../../../build/blackarrow-inventory.zip"
        and after.get("filename") == "../../../build/blackarrow-inventory.zip",
        "Saved plan package filename mismatch",
    )


def verify_package_unchanged(runtime, package, expected_hash):
    """Verify package integrity against state and live Lambda."""
    require(
        package_hash(package) == expected_hash,
        "Local Lambda package changed",
    )

    require(
        state_package_hash(runtime) == expected_hash,
        "Terraform state package hash changed",
    )

    require(
        live_package_hash(runtime) == expected_hash,
        "Live Lambda package hash changed",
    )


def publish_deployment(
    store,
    context,
    state,
    plan_path,
    package,
    private_directory,
    expected_plan_digest,
    expected_package_hash,
):
    """Publish the validated plan, ZIP and deployment manifest."""
    run_id = context["run_id"]
    attempt = context["run_attempt"]

    plan_record = store.publish(
        plan_path,
        run_id,
        attempt,
        "deployment.tfplan",
    )

    require(
        plan_record["sha256"] == expected_plan_digest,
        "Published plan differs from validated plan",
    )

    package_record = store.publish(
        package,
        run_id,
        attempt,
        "blackarrow-inventory.zip",
    )

    require(
        checksum_base64(package_record["sha256"]) == expected_package_hash,
        "Published package differs from verified package",
    )

    manifest = build_manifest(
        context,
        state,
        [plan_record, package_record],
    )

    manifest_path = Path(private_directory) / "deployment-manifest.json"

    write_manifest(
        manifest_path,
        manifest,
        context,
        state,
    )

    manifest_digest = sha256_file(manifest_path)
    manifest_size = manifest_path.stat().st_size

    manifest_record = store.publish(
        manifest_path,
        run_id,
        attempt,
        "deployment-manifest.json",
    )

    require(
        manifest_record["sha256"] == manifest_digest,
        "Published manifest checksum mismatch",
    )

    require(
        manifest_record["size"] == manifest_size,
        "Published manifest size mismatch",
    )

    require(
        sha256_file(manifest_path) == manifest_digest,
        "Manifest changed during publication",
    )

    return manifest_record


def execute_planning(
    root,
    account,
    state_bucket,
    artifact_bucket,
    private_parent,
):
    """Generate and publish an authorized deployment."""
    require(
        state_bucket != artifact_bucket,
        "State and artifact buckets must differ",
    )

    runtime = DeploymentRuntime(
        root,
        account,
        state_bucket,
        PLAN_ROLE,
    )

    store = ArtifactStore(
        artifact_bucket,
        account,
    )

    context = runtime.execution_context()
    runtime.verify_identity(context)

    package = runtime.root / PACKAGE_PATH

    require(
        not package.exists() and not package.is_symlink(),
        "Deployment package already exists",
    )

    package_created = False

    try:
        with tempfile.TemporaryDirectory(
            prefix="blackarrow-deploy-plan-",
            dir=private_parent,
        ) as temporary:
            private = Path(temporary)

            runtime.require_unlocked_state()

            state = runtime.state_snapshot(private)

            runtime.initialize_terraform(private)

            runtime.require_state_unchanged(
                state,
                private,
            )

            print(
                "PASS: Planning identity and state",
                flush=True,
            )

            expected_hash = retrieve_package(
                runtime,
                package,
            )

            package_created = True

            print(
                "PASS: Lambda package integrity",
                flush=True,
            )

            plan_path = generate_saved_plan(
                runtime,
                private / "deployment.tfplan",
            )

            verify_saved_plan(
                runtime,
                plan_path,
                expected_hash,
            )

            plan_digest = sha256_file(plan_path)

            print(
                "PASS: Authorized Lambda tag-only plan",
                flush=True,
            )

            verify_package_unchanged(
                runtime,
                package,
                expected_hash,
            )

            runtime.require_unlocked_state()

            runtime.require_state_unchanged(
                state,
                private,
            )

            require(
                sha256_file(plan_path) == plan_digest,
                "Saved plan changed after validation",
            )

            require(
                runtime.execution_context() == context,
                "Deployment source context changed",
            )

            manifest_record = publish_deployment(
                store,
                context,
                state,
                plan_path,
                package,
                private,
                plan_digest,
                expected_hash,
            )

            runtime.require_unlocked_state()

            runtime.require_state_unchanged(
                state,
                private,
            )

            verify_package_unchanged(
                runtime,
                package,
                expected_hash,
            )

            require(
                sha256_file(plan_path) == plan_digest,
                "Saved plan changed during publication",
            )

            print(
                "PASS: Deployment artifacts published",
                flush=True,
            )

            print(
                "PASS: Final state integrity verification",
                flush=True,
            )

            return manifest_record

    finally:
        if package_created:
            package.unlink(missing_ok=True)
