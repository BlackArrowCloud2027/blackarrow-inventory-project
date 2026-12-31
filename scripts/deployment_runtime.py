"""Runtime security controls for controlled Terraform deployments."""

import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from deployment_artifacts import REGION, require, validate_version
from deployment_manifest import (
    ENVIRONMENT,
    REPOSITORY,
    STATE_KEY,
    validate_context,
    validate_state,
)
from validate_deployment_plan import TF_VERSION

PLAN_ROLE = "blackarrow-github-terraform-plan-role"
APPLY_ROLE = "blackarrow-github-terraform-apply-role"

FUNCTION_NAME = "blackarrow-inventory-dev"

TF_ROOT = "terraform/environments/dev"


class RuntimeSecurityError(Exception):
    """Raised when deployment runtime verification fails."""


def run_command(command, cwd, accepted=(0,), timeout=180):
    """Execute commands without exposing sensitive diagnostics."""
    try:
        result = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            check=False,
            timeout=timeout,
        )
    except (OSError, subprocess.TimeoutExpired):
        raise RuntimeSecurityError("Command execution failed") from None

    if result.returncode not in accepted:
        diagnostic = (result.stdout + result.stderr).lower()

        category = "Command failed"

        if b"accessdenied" in diagnostic or b"access denied" in diagnostic:
            category = "AWS authorization denied"
        elif b"expiredtoken" in diagnostic:
            category = "AWS credentials expired"
        elif b"error acquiring the state lock" in diagnostic:
            category = "Terraform state lock unavailable"

        raise RuntimeSecurityError(category)

    return result


def read_json_command(command, cwd):
    """Execute a command and decode its JSON response."""
    result = run_command(command, cwd)

    try:
        data = json.loads(result.stdout)
    except (ValueError, UnicodeError):
        raise RuntimeSecurityError("Invalid command JSON response") from None

    require(isinstance(data, dict), "Unexpected JSON structure")
    return data


class DeploymentRuntime:
    """Verify deployment identity, state and Terraform configuration."""

    def __init__(self, root, account, state_bucket, role):
        self.root = Path(root).resolve()
        self.account = account
        self.state_bucket = state_bucket
        self.role = role

        require(
            isinstance(account, str)
            and re.fullmatch(r"[0-9]{12}", account) is not None,
            "Invalid deployment account",
        )

        require(
            isinstance(state_bucket, str)
            and re.fullmatch(
                r"blackarrow-inventory-tfstate-[a-z0-9-]+",
                state_bucket,
            )
            is not None,
            "Invalid Terraform state bucket",
        )

        require(
            role in {PLAN_ROLE, APPLY_ROLE},
            "Unauthorized deployment role",
        )

        require(
            (self.root / TF_ROOT / "backend.tf").is_file(),
            "Terraform development root missing",
        )

        self.tf = [
            "terraform",
            f"-chdir={self.root / TF_ROOT}",
        ]

        self.aws = [
            "aws",
            "--no-cli-pager",
            "--region",
            REGION,
        ]

    def execution_context(self):
        """Validate the trusted GitHub execution context."""
        require(
            os.environ.get("GITHUB_ACTIONS") == "true",
            "GitHub Actions execution required",
        )

        require(
            os.environ.get("GITHUB_REF") == "refs/heads/main",
            "Unauthorized Git branch",
        )

        require(
            os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch",
            "Unauthorized workflow event",
        )

        require(
            os.environ.get("RUNNER_DEBUG") != "1",
            "Runner debug logging prohibited",
        )

        require(
            not any(key.startswith(("TF_CLI_ARGS", "TF_LOG_")) for key in os.environ),
            "Unexpected Terraform environment override",
        )

        require(
            os.environ.get("TF_LOG", "OFF").upper() == "OFF",
            "Terraform debug logging prohibited",
        )

        require(
            os.environ.get("TF_WORKSPACE", "default") == "default",
            "Unexpected Terraform workspace",
        )

        context = {
            "repository": os.environ.get("GITHUB_REPOSITORY"),
            "commit_sha": os.environ.get("GITHUB_SHA"),
            "run_id": os.environ.get("GITHUB_RUN_ID"),
            "run_attempt": os.environ.get("GITHUB_RUN_ATTEMPT"),
            "environment": ENVIRONMENT,
            "account": self.account,
            "region": REGION,
            "terraform_version": TF_VERSION,
        }

        validate_context(context)

        require(
            context["repository"] == REPOSITORY,
            "Repository identity mismatch",
        )

        head = (
            run_command(
                ["git", "rev-parse", "HEAD"],
                self.root,
            )
            .stdout.decode()
            .strip()
        )

        require(
            head == context["commit_sha"],
            "Checked-out commit mismatch",
        )

        status = run_command(
            [
                "git",
                "status",
                "--porcelain",
                "--untracked-files=all",
            ],
            self.root,
        ).stdout

        require(not status.strip(), "Working tree is not clean")

        return context

    def verify_identity(self, context):
        """Verify the temporary AWS role session."""
        validate_context(context)

        require(
            context["account"] == self.account,
            "AWS context account mismatch",
        )

        identity = read_json_command(
            self.aws
            + [
                "sts",
                "get-caller-identity",
                "--output",
                "json",
            ],
            self.root,
        )

        session = f"blackarrow-{context['run_id']}-{context['run_attempt']}"

        expected_arn = f"arn:aws:sts::{self.account}:assumed-role/{self.role}/{session}"

        require(
            identity.get("Account") == self.account,
            "AWS account mismatch",
        )

        require(
            identity.get("Arn") == expected_arn,
            "AWS role session mismatch",
        )

        require(
            bool(os.environ.get("AWS_SESSION_TOKEN")),
            "Temporary AWS credentials required",
        )

    def initialize_terraform(self, private_directory):
        """Initialize the locked development Terraform backend."""
        private_directory = Path(private_directory).resolve()

        require(
            private_directory.is_dir(),
            "Private runtime directory missing",
        )

        version = read_json_command(
            self.tf + ["version", "-json"],
            self.root,
        )

        require(
            version.get("terraform_version") == TF_VERSION,
            "Unexpected Terraform CLI version",
        )

        data_directory = private_directory / "terraform-data"
        backend = private_directory / "backend.tfbackend"

        require(
            not data_directory.exists() and not backend.exists(),
            "Runtime directory already initialized",
        )

        os.environ["TF_DATA_DIR"] = str(data_directory)
        os.environ["TF_VAR_expected_account_id"] = self.account
        os.environ["TF_WORKSPACE"] = "default"
        os.environ["TF_IN_AUTOMATION"] = "true"
        os.environ["TF_INPUT"] = "false"

        with backend.open("x", encoding="utf-8", newline="\n") as stream:
            stream.write(
                f"bucket = {json.dumps(self.state_bucket)}\n"
                "allowed_account_ids = "
                f"[{json.dumps(self.account)}]\n"
            )

        run_command(
            self.tf
            + [
                "init",
                "-input=false",
                "-no-color",
                "-lockfile=readonly",
                f"-backend-config={backend}",
            ],
            self.root,
            timeout=240,
        )

        workspace = (
            run_command(
                self.tf + ["workspace", "show"],
                self.root,
            )
            .stdout.decode()
            .strip()
        )

        require(
            workspace == "default",
            "Unexpected initialized Terraform workspace",
        )

    def state_snapshot(self, private_directory):
        """Capture state integrity metadata without logging state."""
        with tempfile.TemporaryDirectory(
            prefix="state-",
            dir=private_directory,
        ) as temporary:
            path = Path(temporary) / "state.json"

            metadata = read_json_command(
                self.aws
                + [
                    "s3api",
                    "get-object",
                    "--bucket",
                    self.state_bucket,
                    "--expected-bucket-owner",
                    self.account,
                    "--key",
                    STATE_KEY,
                    "--output",
                    "json",
                    str(path),
                ],
                self.root,
            )

            version = metadata.get("VersionId")
            validate_version(version)

            raw = path.read_bytes()

            try:
                state = json.loads(raw)
            except (ValueError, UnicodeError):
                raise RuntimeSecurityError("Invalid Terraform state JSON") from None

            require(
                isinstance(state, dict),
                "Unexpected Terraform state structure",
            )

            record = {
                "key": STATE_KEY,
                "lineage": state.get("lineage"),
                "serial": state.get("serial"),
                "version_id": version,
                "sha256": hashlib.sha256(raw).hexdigest(),
            }

            validate_state(record)
            return record

    def require_state_unchanged(self, expected_state, private_directory):
        """Reject a deployment if its Terraform state has changed."""
        validate_state(expected_state)

        current = self.state_snapshot(private_directory)

        require(
            current == expected_state,
            "Terraform state changed since planning",
        )

    def require_unlocked_state(self):
        """Verify no Terraform state lock currently exists."""
        lock_key = STATE_KEY + ".tflock"

        listing = read_json_command(
            self.aws
            + [
                "s3api",
                "list-objects-v2",
                "--bucket",
                self.state_bucket,
                "--expected-bucket-owner",
                self.account,
                "--prefix",
                lock_key,
                "--max-keys",
                "1000",
                "--no-paginate",
                "--output",
                "json",
            ],
            self.root,
        )

        require(
            listing.get("IsTruncated") is False,
            "Incomplete state lock listing",
        )

        require(
            not any(
                item.get("Key") == lock_key for item in listing.get("Contents", [])
            ),
            "Terraform state is locked",
        )
