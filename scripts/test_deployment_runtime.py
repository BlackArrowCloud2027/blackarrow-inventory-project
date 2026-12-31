"""Security tests for controlled deployment runtime."""

import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from deployment_artifacts import ArtifactError
from deployment_manifest import REPOSITORY, STATE_KEY
from deployment_runtime import (
    APPLY_ROLE,
    PLAN_ROLE,
    TF_ROOT,
    DeploymentRuntime,
    RuntimeSecurityError,
    run_command,
)
from validate_deployment_plan import TF_VERSION

ACCOUNT = "123456789012"
STATE_BUCKET = "blackarrow-inventory-tfstate-test"
COMMIT = "a" * 40
RUN_ID = "123456789"
RUN_ATTEMPT = "1"


class RuntimeTests(unittest.TestCase):
    """Verify runtime execution and state security."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)

        terraform_root = self.root / TF_ROOT
        terraform_root.mkdir(parents=True)

        (terraform_root / "backend.tf").write_text(
            'terraform { backend "s3" {} }',
            encoding="utf-8",
        )

        self.runtime = DeploymentRuntime(
            self.root,
            ACCOUNT,
            STATE_BUCKET,
            PLAN_ROLE,
        )

        self.environment = {
            "GITHUB_ACTIONS": "true",
            "GITHUB_REF": "refs/heads/main",
            "GITHUB_EVENT_NAME": "workflow_dispatch",
            "GITHUB_REPOSITORY": REPOSITORY,
            "GITHUB_SHA": COMMIT,
            "GITHUB_RUN_ID": RUN_ID,
            "GITHUB_RUN_ATTEMPT": RUN_ATTEMPT,
            "AWS_SESSION_TOKEN": "synthetic-token",
            "TF_WORKSPACE": "default",
            "TF_LOG": "OFF",
        }

        self.context = {
            "repository": REPOSITORY,
            "commit_sha": COMMIT,
            "run_id": RUN_ID,
            "run_attempt": RUN_ATTEMPT,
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

        self.identity = {
            "Account": ACCOUNT,
            "Arn": (
                f"arn:aws:sts::{ACCOUNT}:"
                f"assumed-role/{PLAN_ROLE}/"
                f"blackarrow-{RUN_ID}-{RUN_ATTEMPT}"
            ),
        }

    def command_result(self, stdout=b"", returncode=0):
        return subprocess.CompletedProcess(
            args=[],
            returncode=returncode,
            stdout=stdout,
            stderr=b"",
        )

    def execution_context(self):
        with (
            patch.dict(os.environ, self.environment, clear=True),
            patch(
                "deployment_runtime.run_command",
                side_effect=[
                    self.command_result(COMMIT.encode()),
                    self.command_result(),
                ],
            ),
        ):
            return self.runtime.execution_context()

    def assert_context_rejected(self):
        with self.assertRaises(ArtifactError):
            self.execution_context()

    def verify_identity(self):
        with (
            patch.dict(os.environ, self.environment, clear=True),
            patch(
                "deployment_runtime.read_json_command",
                return_value=self.identity,
            ),
        ):
            self.runtime.verify_identity(self.context)

    def assert_identity_rejected(self):
        with self.assertRaises(ArtifactError):
            self.verify_identity()

    def test_valid_runtime(self):
        self.assertEqual(self.runtime.account, ACCOUNT)
        self.assertEqual(self.runtime.role, PLAN_ROLE)

    def test_apply_role_allowed(self):
        runtime = DeploymentRuntime(
            self.root,
            ACCOUNT,
            STATE_BUCKET,
            APPLY_ROLE,
        )
        self.assertEqual(runtime.role, APPLY_ROLE)

    def test_invalid_account(self):
        with self.assertRaises(ArtifactError):
            DeploymentRuntime(
                self.root,
                "invalid",
                STATE_BUCKET,
                PLAN_ROLE,
            )

    def test_invalid_state_bucket(self):
        with self.assertRaises(ArtifactError):
            DeploymentRuntime(
                self.root,
                ACCOUNT,
                "unauthorized-bucket",
                PLAN_ROLE,
            )

    def test_unauthorized_role(self):
        with self.assertRaises(ArtifactError):
            DeploymentRuntime(
                self.root,
                ACCOUNT,
                STATE_BUCKET,
                "administrator",
            )

    def test_missing_terraform_root(self):
        with self.assertRaises(ArtifactError):
            DeploymentRuntime(
                self.root / "missing",
                ACCOUNT,
                STATE_BUCKET,
                PLAN_ROLE,
            )

    def test_authorized_execution_context(self):
        self.assertEqual(
            self.execution_context(),
            self.context,
        )

    def test_non_github_execution(self):
        self.environment["GITHUB_ACTIONS"] = "false"
        self.assert_context_rejected()

    def test_unauthorized_branch(self):
        self.environment["GITHUB_REF"] = "refs/heads/feature/test"
        self.assert_context_rejected()

    def test_unauthorized_event(self):
        self.environment["GITHUB_EVENT_NAME"] = "pull_request"
        self.assert_context_rejected()

    def test_unauthorized_repository(self):
        self.environment["GITHUB_REPOSITORY"] = "other/repository"
        self.assert_context_rejected()

    def test_invalid_commit(self):
        self.environment["GITHUB_SHA"] = "invalid"
        self.assert_context_rejected()

    def test_runner_debug_enabled(self):
        self.environment["RUNNER_DEBUG"] = "1"
        self.assert_context_rejected()

    def test_terraform_debug_enabled(self):
        self.environment["TF_LOG"] = "TRACE"
        self.assert_context_rejected()

    def test_terraform_cli_override(self):
        self.environment["TF_CLI_ARGS_plan"] = "-refresh=false"
        self.assert_context_rejected()

    def test_terraform_log_override(self):
        self.environment["TF_LOG_PATH"] = "debug.log"
        self.assert_context_rejected()

    def test_wrong_workspace(self):
        self.environment["TF_WORKSPACE"] = "production"
        self.assert_context_rejected()

    def test_wrong_checked_out_commit(self):
        with (
            patch.dict(os.environ, self.environment, clear=True),
            patch(
                "deployment_runtime.run_command",
                return_value=self.command_result(b"wrong-commit"),
            ),
            self.assertRaises(ArtifactError),
        ):
            self.runtime.execution_context()

    def test_dirty_working_tree(self):
        with (
            patch.dict(os.environ, self.environment, clear=True),
            patch(
                "deployment_runtime.run_command",
                side_effect=[
                    self.command_result(COMMIT.encode()),
                    self.command_result(b" M main.tf"),
                ],
            ),
            self.assertRaises(ArtifactError),
        ):
            self.runtime.execution_context()

    def test_valid_aws_identity(self):
        self.verify_identity()

    def test_wrong_aws_account(self):
        self.identity["Account"] = "999999999999"
        self.assert_identity_rejected()

    def test_wrong_role_session(self):
        self.identity["Arn"] = self.identity["Arn"].replace(
            PLAN_ROLE,
            APPLY_ROLE,
        )
        self.assert_identity_rejected()

    def test_wrong_session_name(self):
        self.identity["Arn"] = self.identity["Arn"].replace(
            RUN_ID,
            "999999999",
        )
        self.assert_identity_rejected()

    def test_missing_session_token(self):
        del self.environment["AWS_SESSION_TOKEN"]
        self.assert_identity_rejected()

    def test_unchanged_state(self):
        with patch.object(
            self.runtime,
            "state_snapshot",
            return_value=self.state.copy(),
        ):
            self.runtime.require_state_unchanged(
                self.state,
                self.root,
            )

    def test_changed_state(self):
        changes = {
            "serial": 43,
            "version_id": "different-version",
            "sha256": "c" * 64,
            "lineage": "87654321-1234-1234-1234-123456789012",
        }

        for field, value in changes.items():
            changed = self.state.copy()
            changed[field] = value

            with (
                self.subTest(field=field),
                patch.object(
                    self.runtime,
                    "state_snapshot",
                    return_value=changed,
                ),
                self.assertRaises(ArtifactError),
            ):
                self.runtime.require_state_unchanged(
                    self.state,
                    self.root,
                )

    def test_unlocked_state(self):
        with patch(
            "deployment_runtime.read_json_command",
            return_value={
                "IsTruncated": False,
                "Contents": [],
            },
        ):
            self.runtime.require_unlocked_state()

    def test_locked_state(self):
        with (
            patch(
                "deployment_runtime.read_json_command",
                return_value={
                    "IsTruncated": False,
                    "Contents": [{"Key": STATE_KEY + ".tflock"}],
                },
            ),
            self.assertRaises(ArtifactError),
        ):
            self.runtime.require_unlocked_state()

    def test_truncated_lock_listing(self):
        with (
            patch(
                "deployment_runtime.read_json_command",
                return_value={"IsTruncated": True},
            ),
            self.assertRaises(ArtifactError),
        ):
            self.runtime.require_unlocked_state()

    def test_wrong_terraform_version(self):
        with (
            patch(
                "deployment_runtime.read_json_command",
                return_value={"terraform_version": "1.0.0"},
            ),
            self.assertRaises(ArtifactError),
        ):
            self.runtime.initialize_terraform(self.root)

    def test_successful_terraform_initialization(self):
        with (
            patch.dict(os.environ, self.environment, clear=True),
            patch(
                "deployment_runtime.read_json_command",
                return_value={"terraform_version": TF_VERSION},
            ),
            patch(
                "deployment_runtime.run_command",
                side_effect=[
                    self.command_result(),
                    self.command_result(b"default"),
                ],
            ) as mocked,
        ):
            self.runtime.initialize_terraform(self.root)

            self.assertEqual(
                os.environ["TF_VAR_expected_account_id"],
                ACCOUNT,
            )

        command = mocked.call_args_list[0].args[0]
        self.assertIn("-lockfile=readonly", command)
        self.assertIn("-input=false", command)

        backend = (self.root / "backend.tfbackend").read_text(encoding="utf-8")

        self.assertIn(json.dumps(STATE_BUCKET), backend)
        self.assertIn(json.dumps(ACCOUNT), backend)

    def test_command_failure(self):
        with (
            patch(
                "deployment_runtime.subprocess.run",
                return_value=self.command_result(returncode=1),
            ),
            self.assertRaises(RuntimeSecurityError),
        ):
            run_command(["synthetic"], self.root)

    def test_command_timeout(self):
        with (
            patch(
                "deployment_runtime.subprocess.run",
                side_effect=subprocess.TimeoutExpired(
                    cmd="synthetic",
                    timeout=1,
                ),
            ),
            self.assertRaises(RuntimeSecurityError),
        ):
            run_command(["synthetic"], self.root)


if __name__ == "__main__":
    unittest.main(verbosity=2)
