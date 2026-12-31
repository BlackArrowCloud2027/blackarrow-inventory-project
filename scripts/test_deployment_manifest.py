"""Security tests for controlled deployment manifests."""

import copy
import json
import tempfile
import unittest
from pathlib import Path

from deployment_artifacts import ArtifactError, artifact_key
from deployment_manifest import (
    AUTHORIZED_CHANGE,
    ENVIRONMENT,
    REPOSITORY,
    STATE_KEY,
    build_manifest,
    read_manifest,
    validate_manifest,
    write_manifest,
)
from validate_deployment_plan import TF_VERSION


class ManifestTests(unittest.TestCase):
    """Verify deployment identity and artifact integrity controls."""

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)

        self.root = Path(self.temp.name)
        self.path = self.root / "deployment-manifest.json"

        self.context = {
            "repository": REPOSITORY,
            "commit_sha": "a" * 40,
            "run_id": "123456789",
            "run_attempt": "1",
            "environment": ENVIRONMENT,
            "account": "123456789012",
            "region": "us-east-1",
            "terraform_version": TF_VERSION,
        }

        self.state = {
            "key": STATE_KEY,
            "lineage": "12345678-1234-1234-1234-123456789012",
            "serial": 42,
            "version_id": "test-state-version",
            "sha256": "b" * 64,
        }

        self.artifacts = [
            self.make_artifact("deployment.tfplan", "c" * 64),
            self.make_artifact("blackarrow-inventory.zip", "d" * 64),
        ]

        self.manifest = build_manifest(
            self.context,
            self.state,
            self.artifacts,
        )

    def make_artifact(self, name, digest):
        return {
            "name": name,
            "key": artifact_key(
                self.context["run_id"],
                self.context["run_attempt"],
                name,
            ),
            "version_id": "test-version-" + name,
            "sha256": digest,
            "size": 1024,
        }

    def assert_rejected(self):
        with self.assertRaises(ArtifactError):
            validate_manifest(
                self.manifest,
                self.context,
                self.state,
            )

    def test_valid_manifest(self):
        records = validate_manifest(
            self.manifest,
            self.context,
            self.state,
        )
        self.assertEqual(
            set(records),
            {"deployment.tfplan", "blackarrow-inventory.zip"},
        )

    def test_wrong_commit(self):
        self.manifest["context"]["commit_sha"] = "e" * 40
        self.assert_rejected()

    def test_invalid_commit(self):
        self.manifest["context"]["commit_sha"] = "invalid"
        self.assert_rejected()

    def test_wrong_repository(self):
        self.manifest["context"]["repository"] = "other/repository"
        self.assert_rejected()

    def test_wrong_account(self):
        self.manifest["context"]["account"] = "999999999999"
        self.assert_rejected()

    def test_wrong_run_id(self):
        self.manifest["context"]["run_id"] = "999999999"
        self.assert_rejected()

    def test_wrong_run_attempt(self):
        self.manifest["context"]["run_attempt"] = "2"
        self.assert_rejected()

    def test_wrong_environment(self):
        self.manifest["context"]["environment"] = "prod"
        self.assert_rejected()

    def test_wrong_region(self):
        self.manifest["context"]["region"] = "us-west-2"
        self.assert_rejected()

    def test_wrong_terraform_version(self):
        self.manifest["context"]["terraform_version"] = "1.0.0"
        self.assert_rejected()

    def test_wrong_state_serial(self):
        self.manifest["state"]["serial"] = 43
        self.assert_rejected()

    def test_wrong_state_lineage(self):
        self.manifest["state"]["lineage"] = "87654321-1234-1234-1234-123456789012"
        self.assert_rejected()

    def test_wrong_state_version(self):
        self.manifest["state"]["version_id"] = "different-version"
        self.assert_rejected()

    def test_wrong_state_checksum(self):
        self.manifest["state"]["sha256"] = "f" * 64
        self.assert_rejected()

    def test_administrative_state_key(self):
        self.manifest["state"]["key"] = "security/github-oidc/terraform.tfstate"
        self.assert_rejected()

    def test_negative_state_serial(self):
        self.manifest["state"]["serial"] = -1
        self.assert_rejected()

    def test_missing_artifact(self):
        self.manifest["artifacts"].pop()
        self.assert_rejected()

    def test_duplicate_artifact(self):
        self.manifest["artifacts"][1] = copy.deepcopy(self.manifest["artifacts"][0])
        self.assert_rejected()

    def test_wrong_artifact_key(self):
        self.manifest["artifacts"][0]["key"] = "unauthorized/key"
        self.assert_rejected()

    def test_wrong_artifact_name(self):
        self.manifest["artifacts"][0]["name"] = "unauthorized.zip"
        self.assert_rejected()

    def test_invalid_artifact_checksum(self):
        self.manifest["artifacts"][0]["sha256"] = "invalid"
        self.assert_rejected()

    def test_missing_artifact_version(self):
        self.manifest["artifacts"][0]["version_id"] = "null"
        self.assert_rejected()

    def test_invalid_artifact_size(self):
        self.manifest["artifacts"][0]["size"] = 0
        self.assert_rejected()

    def test_wrong_authorized_resource(self):
        self.manifest["authorized_change"]["resource"] = (
            "module.iam.aws_iam_role.example"
        )
        self.assert_rejected()

    def test_wrong_authorized_action(self):
        self.manifest["authorized_change"]["action"] = "delete"
        self.assert_rejected()

    def test_wrong_authorized_tag(self):
        self.manifest["authorized_change"]["tag_key"] = "Unauthorized"
        self.assert_rejected()

    def test_wrong_authorized_value(self):
        self.manifest["authorized_change"]["tag_value"] = "incorrect"
        self.assert_rejected()

    def test_wrong_schema_version(self):
        self.manifest["schema_version"] = "2.0"
        self.assert_rejected()

    def test_unexpected_manifest_field(self):
        self.manifest["unexpected"] = True
        self.assert_rejected()

    def test_unexpected_context_field(self):
        self.manifest["context"]["unexpected"] = True
        self.assert_rejected()

    def test_unexpected_artifact_field(self):
        self.manifest["artifacts"][0]["unexpected"] = True
        self.assert_rejected()

    def test_manifest_round_trip(self):
        write_manifest(
            self.path,
            self.manifest,
            self.context,
            self.state,
        )

        loaded = read_manifest(
            self.path,
            self.context,
            self.state,
        )

        self.assertEqual(loaded, self.manifest)
        self.assertEqual(
            loaded["authorized_change"],
            AUTHORIZED_CHANGE,
        )

    def test_manifest_overwrite(self):
        self.path.write_text("existing", encoding="utf-8")

        with self.assertRaises(ArtifactError):
            write_manifest(
                self.path,
                self.manifest,
                self.context,
                self.state,
            )

        self.assertEqual(
            self.path.read_text(encoding="utf-8"),
            "existing",
        )

    def test_duplicate_json_keys(self):
        self.path.write_text(
            '{"schema_version":"1.0","schema_version":"2.0"}',
            encoding="utf-8",
        )

        with self.assertRaises(ArtifactError):
            read_manifest(
                self.path,
                self.context,
                self.state,
            )

    def test_missing_manifest(self):
        with self.assertRaises(ArtifactError):
            read_manifest(
                self.path,
                self.context,
                self.state,
            )

    def test_oversized_manifest(self):
        self.path.write_bytes(b"X" * 65537)

        with self.assertRaises(ArtifactError):
            read_manifest(
                self.path,
                self.context,
                self.state,
            )

    def test_invalid_json(self):
        self.path.write_text("invalid JSON", encoding="utf-8")

        with self.assertRaises(json.JSONDecodeError):
            read_manifest(
                self.path,
                self.context,
                self.state,
            )

    def test_wrong_manifest_filename(self):
        with self.assertRaises(ArtifactError):
            write_manifest(
                self.root / "unauthorized.json",
                self.manifest,
                self.context,
                self.state,
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
