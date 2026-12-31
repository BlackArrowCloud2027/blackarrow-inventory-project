"""Security tests for protected deployment apply preflight."""

import base64
import hashlib
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from zipfile import ZipFile

from deployment_apply import (
    MAX_MANIFEST_SIZE,
    MAX_PLAN_SIZE,
    execute_apply_preflight,
    retrieve_approved_artifacts,
    retrieve_approved_manifest,
    validate_manifest_reference,
    verify_apply_readiness,
    verify_retrieved_artifact,
)
from deployment_artifacts import ArtifactError, artifact_key
from deployment_manifest import (
    REPOSITORY,
    STATE_KEY,
    build_manifest,
    write_manifest,
)
from deployment_package import MAX_ARCHIVE_SIZE
from deployment_runtime import APPLY_ROLE
from validate_deployment_plan import TF_VERSION

ACCOUNT = "123456789012"
RUN_ID = "123456789"
ATTEMPT = "1"

STATE_BUCKET = "blackarrow-inventory-tfstate-test"
ARTIFACT_BUCKET = "blackarrow-test-artifacts"


class ApplyTests(unittest.TestCase):
    """Verify protected apply artifact and readiness controls."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name).resolve()

        self.source = self.root / "source"
        self.source.mkdir()

        self.destination = self.root / "destination"
        self.destination.mkdir()

        self.plan = self.source / "deployment.tfplan"
        self.package = self.source / "blackarrow-inventory.zip"

        self.plan.write_bytes(b"synthetic saved plan")

        with ZipFile(self.package, "w") as archive:
            archive.writestr(
                "src/lambda_handler.py",
                "def lambda_handler(event, context): return {}",
            )

        self.context = {
            "repository": REPOSITORY,
            "commit_sha": "a" * 40,
            "run_id": RUN_ID,
            "run_attempt": ATTEMPT,
            "environment": "dev",
            "account": ACCOUNT,
            "region": "us-east-1",
            "terraform_version": TF_VERSION,
        }

        self.state = {
            "key": STATE_KEY,
            "lineage": "12345678-1234-1234-1234-123456789012",
            "serial": 42,
            "version_id": "state-version-001",
            "sha256": "b" * 64,
        }

        self.plan_record = self.make_record(self.plan)
        self.package_record = self.make_record(self.package)

        self.records = {
            self.plan.name: self.plan_record,
            self.package.name: self.package_record,
        }

        self.expected_hash = base64.b64encode(
            bytes.fromhex(self.package_record["sha256"])
        ).decode("ascii")

        self.manifest_path = self.source / "deployment-manifest.json"

        manifest = build_manifest(
            self.context,
            self.state,
            [self.plan_record, self.package_record],
        )

        write_manifest(
            self.manifest_path,
            manifest,
            self.context,
            self.state,
        )

        self.manifest_reference = self.make_record(self.manifest_path)

        self.store = Mock()
        self.store.retrieve.side_effect = self.synthetic_retrieve

        self.runtime = Mock()
        self.runtime.root = self.root
        self.runtime.execution_context.return_value = self.context
        self.runtime.state_snapshot.return_value = self.state

    def make_record(self, path):
        content = path.read_bytes()

        return {
            "name": path.name,
            "key": artifact_key(
                RUN_ID,
                ATTEMPT,
                path.name,
            ),
            "version_id": "version-" + path.name,
            "sha256": hashlib.sha256(content).hexdigest(),
            "size": len(content),
        }

    def synthetic_retrieve(
        self,
        destination,
        record,
        run_id,
        run_attempt,
    ):
        self.assertEqual(run_id, RUN_ID)
        self.assertEqual(run_attempt, ATTEMPT)

        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)

        content = (self.source / record["name"]).read_bytes()

        with destination.open("xb") as stream:
            stream.write(content)

        return destination

    def assert_reference_rejected(self):
        with self.assertRaises(ArtifactError):
            validate_manifest_reference(
                self.manifest_reference,
                self.context,
            )

    def retrieve_manifest(self):
        return retrieve_approved_manifest(
            self.store,
            self.context,
            self.state,
            self.manifest_reference,
            self.destination,
        )

    def retrieve_artifacts(self):
        return retrieve_approved_artifacts(
            self.store,
            self.context,
            self.records,
            self.destination / self.plan.name,
            self.destination / self.package.name,
        )

    def verify_readiness(self):
        return verify_apply_readiness(
            self.runtime,
            self.context,
            self.state,
            self.records,
            self.plan,
            self.package,
            self.expected_hash,
            self.root,
        )

    def test_valid_manifest_reference(self):
        validate_manifest_reference(
            self.manifest_reference,
            self.context,
        )

    def test_wrong_manifest_name(self):
        self.manifest_reference["name"] = "incorrect.json"
        self.assert_reference_rejected()

    def test_wrong_manifest_key(self):
        self.manifest_reference["key"] = "unauthorized/key"
        self.assert_reference_rejected()

    def test_wrong_manifest_run(self):
        self.manifest_reference["key"] = artifact_key(
            "999999999",
            ATTEMPT,
            "deployment-manifest.json",
        )
        self.assert_reference_rejected()

    def test_invalid_manifest_checksum(self):
        self.manifest_reference["sha256"] = "invalid"
        self.assert_reference_rejected()

    def test_missing_manifest_version(self):
        self.manifest_reference["version_id"] = "null"
        self.assert_reference_rejected()

    def test_invalid_manifest_version_characters(self):
        for version in (
            "version\ninjection",
            " version",
            "version ",
            "version\x7f",
        ):
            self.manifest_reference["version_id"] = version

            with self.subTest(version=version):
                self.assert_reference_rejected()

    def test_oversized_manifest(self):
        self.manifest_reference["size"] = MAX_MANIFEST_SIZE + 1
        self.assert_reference_rejected()

    def test_invalid_manifest_size(self):
        for size in (0, -1, True, "1024"):
            self.manifest_reference["size"] = size

            with self.subTest(size=size):
                self.assert_reference_rejected()

    def test_unexpected_manifest_reference_field(self):
        self.manifest_reference["unexpected"] = True
        self.assert_reference_rejected()

    def test_valid_retrieved_artifact(self):
        verify_retrieved_artifact(
            self.plan,
            self.plan_record,
        )

    def test_missing_retrieved_artifact(self):
        self.plan.unlink()

        with self.assertRaises(ArtifactError):
            verify_retrieved_artifact(
                self.plan,
                self.plan_record,
            )

    def test_wrong_retrieved_artifact_size(self):
        self.plan_record["size"] += 1

        with self.assertRaises(ArtifactError):
            verify_retrieved_artifact(
                self.plan,
                self.plan_record,
            )

    def test_wrong_retrieved_artifact_checksum(self):
        self.plan_record["sha256"] = "f" * 64

        with self.assertRaises(ArtifactError):
            verify_retrieved_artifact(
                self.plan,
                self.plan_record,
            )

    def test_successful_manifest_retrieval(self):
        records = self.retrieve_manifest()
        self.assertEqual(records, self.records)

    def test_corrupted_manifest_retrieval(self):
        content = self.manifest_path.read_bytes()

        self.manifest_path.write_bytes(b"X" * len(content))

        with self.assertRaises(ArtifactError):
            self.retrieve_manifest()

    def test_stale_manifest_state(self):
        self.state["serial"] += 1

        with self.assertRaises(ArtifactError):
            self.retrieve_manifest()

    def test_wrong_manifest_commit(self):
        self.context["commit_sha"] = "d" * 40

        with self.assertRaises(ArtifactError):
            self.retrieve_manifest()

    def test_successful_artifact_retrieval(self):
        result = self.retrieve_artifacts()

        self.assertEqual(result, self.expected_hash)
        self.assertEqual(self.store.retrieve.call_count, 2)

    def test_oversized_saved_plan(self):
        self.plan_record["size"] = MAX_PLAN_SIZE + 1

        with self.assertRaises(ArtifactError):
            self.retrieve_artifacts()

        self.store.retrieve.assert_not_called()

    def test_oversized_package(self):
        self.package_record["size"] = MAX_ARCHIVE_SIZE + 1

        with self.assertRaises(ArtifactError):
            self.retrieve_artifacts()

        self.store.retrieve.assert_not_called()

    def test_corrupted_plan_retrieval(self):
        self.plan.write_bytes(b"X" * self.plan_record["size"])

        with self.assertRaises(ArtifactError):
            self.retrieve_artifacts()

        self.assertEqual(self.store.retrieve.call_count, 1)

    def test_corrupted_package_retrieval(self):
        self.package.write_bytes(b"X" * self.package_record["size"])

        with self.assertRaises(ArtifactError):
            self.retrieve_artifacts()

    def test_artifact_retrieval_failure(self):
        self.store.retrieve.side_effect = ArtifactError("Synthetic retrieval failure")

        with self.assertRaises(ArtifactError):
            self.retrieve_artifacts()

    def test_successful_readiness(self):
        with (
            patch("deployment_apply.verify_saved_plan") as plan,
            patch("deployment_apply.verify_package_unchanged") as package,
        ):
            self.verify_readiness()

        plan.assert_called_once()
        package.assert_called_once()

        self.runtime.verify_identity.assert_called_once_with(self.context)

        self.runtime.require_unlocked_state.assert_called_once()

        self.runtime.require_state_unchanged.assert_called_once_with(
            self.state,
            self.root,
        )

    def test_changed_source_context(self):
        changed = self.context.copy()
        changed["commit_sha"] = "d" * 40

        self.runtime.execution_context.return_value = changed

        with (
            patch("deployment_apply.verify_saved_plan") as mocked,
            self.assertRaises(ArtifactError),
        ):
            self.verify_readiness()

        mocked.assert_not_called()

    def test_saved_plan_validation_failure(self):
        with (
            patch(
                "deployment_apply.verify_saved_plan",
                side_effect=ArtifactError("Unauthorized plan"),
            ),
            patch("deployment_apply.verify_package_unchanged") as mocked,
            self.assertRaises(ArtifactError),
        ):
            self.verify_readiness()

        mocked.assert_not_called()

    def test_changed_state_before_apply(self):
        self.runtime.require_state_unchanged.side_effect = ArtifactError(
            "State changed"
        )

        with (
            patch("deployment_apply.verify_saved_plan"),
            patch("deployment_apply.verify_package_unchanged"),
            self.assertRaises(ArtifactError),
        ):
            self.verify_readiness()

    def test_locked_state_before_apply(self):
        self.runtime.require_unlocked_state.side_effect = ArtifactError("State locked")

        with (
            patch("deployment_apply.verify_saved_plan"),
            patch("deployment_apply.verify_package_unchanged"),
            self.assertRaises(ArtifactError),
        ):
            self.verify_readiness()

        self.runtime.require_state_unchanged.assert_not_called()

    def test_identical_state_and_artifact_buckets(self):
        with (
            patch("deployment_apply.DeploymentRuntime") as mocked,
            self.assertRaises(ArtifactError),
        ):
            execute_apply_preflight(
                self.root,
                ACCOUNT,
                STATE_BUCKET,
                STATE_BUCKET,
                self.root,
                self.manifest_reference,
            )

        mocked.assert_not_called()

    def test_complete_preflight(self):
        with (
            patch(
                "deployment_apply.DeploymentRuntime",
                return_value=self.runtime,
            ) as runtime_class,
            patch(
                "deployment_apply.ArtifactStore",
                return_value=self.store,
            ),
            patch("deployment_apply.verify_saved_plan"),
            patch("deployment_apply.verify_package_unchanged"),
        ):
            result = execute_apply_preflight(
                self.root,
                ACCOUNT,
                STATE_BUCKET,
                ARTIFACT_BUCKET,
                self.root,
                self.manifest_reference,
            )

        self.assertEqual(
            result,
            {
                "preflight_passed": True,
                "applied": False,
            },
        )

        runtime_class.assert_called_once_with(
            self.root,
            ACCOUNT,
            STATE_BUCKET,
            APPLY_ROLE,
        )

        self.assertEqual(self.store.retrieve.call_count, 3)

        self.assertFalse((self.root / "build/blackarrow-inventory.zip").exists())

        self.assertEqual(
            list(self.root.glob("blackarrow-deploy-apply-*")),
            [],
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
