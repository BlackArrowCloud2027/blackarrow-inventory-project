"""Security tests for controlled deployment planning orchestration."""

import base64
import hashlib
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

from deployment_artifacts import ArtifactError, artifact_key
from deployment_plan import (
    execute_planning,
    generate_saved_plan,
    publish_deployment,
    verify_package_unchanged,
)
from deployment_runtime import RuntimeSecurityError
from validate_deployment_plan import TF_VERSION

ACCOUNT = "123456789012"
RUN_ID = "123456789"
ATTEMPT = "1"
STATE_BUCKET = "blackarrow-inventory-tfstate-test"
ARTIFACT_BUCKET = "blackarrow-test-artifacts"


class PlanningTests(unittest.TestCase):
    """Verify controlled planning and publication behavior."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.plan = self.root / "deployment.tfplan"
        self.package = self.root / "blackarrow-inventory.zip"

        self.plan.write_bytes(b"synthetic deployment plan")
        self.package.write_bytes(b"synthetic Lambda package")

        self.plan_digest = hashlib.sha256(self.plan.read_bytes()).hexdigest()

        self.package_digest = hashlib.sha256(self.package.read_bytes()).hexdigest()

        self.package_hash = base64.b64encode(bytes.fromhex(self.package_digest)).decode(
            "ascii"
        )

        self.context = {
            "repository": ("BlackArrowCloud2027/blackarrow-inventory-project"),
            "commit_sha": "a" * 40,
            "run_id": RUN_ID,
            "run_attempt": ATTEMPT,
            "environment": "dev",
            "account": ACCOUNT,
            "region": "us-east-1",
            "terraform_version": TF_VERSION,
        }

        self.state = {
            "key": "inventory/dev/terraform.tfstate",
            "lineage": "12345678-1234-1234-1234-123456789012",
            "serial": 42,
            "version_id": "state-version-001",
            "sha256": "b" * 64,
        }

        self.runtime = SimpleNamespace(
            root=self.root,
            account=ACCOUNT,
            tf=["terraform"],
        )

        self.store = Mock()

        self.plan_record = self.make_record(
            self.plan,
            self.plan_digest,
        )

        self.package_record = self.make_record(
            self.package,
            self.package_digest,
        )

        self.manifest_record = {
            "name": "deployment-manifest.json",
            "key": artifact_key(
                RUN_ID,
                ATTEMPT,
                "deployment-manifest.json",
            ),
            "version_id": "manifest-version",
            "sha256": "c" * 64,
            "size": 1024,
        }

    def make_record(self, path, digest):
        return {
            "name": path.name,
            "key": artifact_key(
                RUN_ID,
                ATTEMPT,
                path.name,
            ),
            "version_id": "version-" + path.name,
            "sha256": digest,
            "size": path.stat().st_size,
        }

    def publish(self):
        return publish_deployment(
            self.store,
            self.context,
            self.state,
            self.plan,
            self.package,
            self.root,
            self.plan_digest,
            self.package_hash,
        )

    def test_successful_publication(self):
        def synthetic_publish(path, run_id, attempt, name):
            self.assertEqual(run_id, RUN_ID)
            self.assertEqual(attempt, ATTEMPT)

            if name == "deployment.tfplan":
                return self.plan_record

            if name == "blackarrow-inventory.zip":
                return self.package_record

            path = Path(path)

            self.manifest_record = self.make_record(
                path,
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )

            return self.manifest_record

        self.store.publish.side_effect = synthetic_publish

        result = self.publish()

        self.assertEqual(result, self.manifest_record)
        self.assertEqual(self.store.publish.call_count, 3)

        names = [call.args[3] for call in self.store.publish.call_args_list]

        self.assertEqual(
            names,
            [
                "deployment.tfplan",
                "blackarrow-inventory.zip",
                "deployment-manifest.json",
            ],
        )

    def test_published_plan_hash_mismatch(self):
        self.plan_record["sha256"] = "d" * 64
        self.store.publish.return_value = self.plan_record

        with self.assertRaises(ArtifactError):
            self.publish()

        self.assertEqual(
            self.store.publish.call_count,
            1,
        )

    def test_published_package_hash_mismatch(self):
        self.package_record["sha256"] = "e" * 64

        self.store.publish.side_effect = [
            self.plan_record,
            self.package_record,
        ]

        with self.assertRaises(ArtifactError):
            self.publish()

        self.assertEqual(
            self.store.publish.call_count,
            2,
        )

    def test_plan_publication_failure(self):
        self.store.publish.side_effect = ArtifactError("Synthetic upload failure")

        with self.assertRaises(ArtifactError):
            self.publish()

        self.assertEqual(
            self.store.publish.call_count,
            1,
        )

    def test_package_publication_failure(self):
        self.store.publish.side_effect = [
            self.plan_record,
            ArtifactError("Synthetic package failure"),
        ]

        with self.assertRaises(ArtifactError):
            self.publish()

        self.assertEqual(
            self.store.publish.call_count,
            2,
        )

    def test_manifest_publication_failure(self):
        self.store.publish.side_effect = [
            self.plan_record,
            self.package_record,
            ArtifactError("Synthetic manifest failure"),
        ]

        with self.assertRaises(ArtifactError):
            self.publish()

        self.assertEqual(
            self.store.publish.call_count,
            3,
        )

    def test_invalid_manifest_state(self):
        self.state["serial"] = -1

        self.store.publish.side_effect = [
            self.plan_record,
            self.package_record,
        ]

        with self.assertRaises(ArtifactError):
            self.publish()

        self.assertEqual(
            self.store.publish.call_count,
            2,
        )

    def test_existing_saved_plan(self):
        with (
            patch("deployment_plan.run_command") as mocked,
            self.assertRaises(ArtifactError),
        ):
            generate_saved_plan(
                self.runtime,
                self.plan,
            )

        mocked.assert_not_called()

    def test_successful_saved_plan(self):
        self.plan.unlink()

        def synthetic_command(command, cwd, **kwargs):
            if "plan" in command:
                self.plan.write_bytes(b"generated plan")

        with patch(
            "deployment_plan.run_command",
            side_effect=synthetic_command,
        ) as mocked:
            result = generate_saved_plan(
                self.runtime,
                self.plan,
            )

        self.assertEqual(result, self.plan.resolve())
        self.assertEqual(mocked.call_count, 2)

        plan_call = mocked.call_args_list[1]

        self.assertEqual(
            plan_call.kwargs["accepted"],
            (2,),
        )

        command = plan_call.args[0]

        for argument in (
            "-lock=true",
            "-lock-timeout=60s",
            "-refresh=true",
            "-detailed-exitcode",
            "-var=scheduler_enabled=false",
        ):
            self.assertIn(argument, command)

        self.assertNotIn("apply", command)

    def test_missing_generated_plan(self):
        self.plan.unlink()

        with (
            patch("deployment_plan.run_command"),
            self.assertRaises(ArtifactError),
        ):
            generate_saved_plan(
                self.runtime,
                self.plan,
            )

    def test_terraform_plan_failure(self):
        self.plan.unlink()

        with (
            patch(
                "deployment_plan.run_command",
                side_effect=[
                    None,
                    RuntimeSecurityError("Synthetic plan failure"),
                ],
            ),
            self.assertRaises(RuntimeSecurityError),
        ):
            generate_saved_plan(
                self.runtime,
                self.plan,
            )

        self.assertFalse(self.plan.exists())

    def test_unchanged_package(self):
        with (
            patch(
                "deployment_plan.state_package_hash",
                return_value=self.package_hash,
            ),
            patch(
                "deployment_plan.live_package_hash",
                return_value=self.package_hash,
            ),
        ):
            verify_package_unchanged(
                self.runtime,
                self.package,
                self.package_hash,
            )

    def test_changed_local_package(self):
        self.package.write_bytes(b"modified package")

        with (
            patch("deployment_plan.state_package_hash") as mocked,
            self.assertRaises(ArtifactError),
        ):
            verify_package_unchanged(
                self.runtime,
                self.package,
                self.package_hash,
            )

        mocked.assert_not_called()

    def test_changed_state_package_hash(self):
        with (
            patch(
                "deployment_plan.state_package_hash",
                return_value="incorrect",
            ),
            self.assertRaises(ArtifactError),
        ):
            verify_package_unchanged(
                self.runtime,
                self.package,
                self.package_hash,
            )

    def test_changed_live_package_hash(self):
        with (
            patch(
                "deployment_plan.state_package_hash",
                return_value=self.package_hash,
            ),
            patch(
                "deployment_plan.live_package_hash",
                return_value="incorrect",
            ),
            self.assertRaises(ArtifactError),
        ):
            verify_package_unchanged(
                self.runtime,
                self.package,
                self.package_hash,
            )

    def test_identical_state_and_artifact_buckets(self):
        with (
            patch("deployment_plan.DeploymentRuntime") as mocked,
            self.assertRaises(ArtifactError),
        ):
            execute_planning(
                self.root,
                ACCOUNT,
                STATE_BUCKET,
                STATE_BUCKET,
                self.root,
            )

        mocked.assert_not_called()

    def test_published_manifest_hash_mismatch(self):
        self.store.publish.side_effect = [
            self.plan_record,
            self.package_record,
            self.manifest_record,
        ]

        with self.assertRaises(ArtifactError):
            self.publish()

        self.assertEqual(self.store.publish.call_count, 3)

    def test_published_manifest_size_mismatch(self):
        def synthetic_publish(path, run_id, attempt, name):
            self.assertEqual(run_id, RUN_ID)
            self.assertEqual(attempt, ATTEMPT)

            if name == "deployment.tfplan":
                return self.plan_record

            if name == "blackarrow-inventory.zip":
                return self.package_record

            path = Path(path)

            record = self.make_record(
                path,
                hashlib.sha256(path.read_bytes()).hexdigest(),
            )

            record["size"] += 1

            return record

        self.store.publish.side_effect = synthetic_publish

        with self.assertRaises(ArtifactError):
            self.publish()


if __name__ == "__main__":
    unittest.main(verbosity=2)
