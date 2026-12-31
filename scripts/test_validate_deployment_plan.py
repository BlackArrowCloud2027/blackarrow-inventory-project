"""Security tests for the controlled deployment plan validator."""

import copy
import unittest

from validate_deployment_plan import (
    TAG_KEY,
    TAG_VALUE,
    TARGET,
    TF_VERSION,
    PlanValidationError,
    validate_plan,
)


def valid_plan():
    """Create a synthetic authorized deployment plan."""
    tags = {
        "Name": "blackarrow-inventory-dev",
        "Environment": "dev",
        "ManagedBy": "Terraform",
        "Owner": "BlackArrowCloud",
        "CostCenter": "PersonalLab",
    }

    before = {
        "function_name": "blackarrow-inventory-dev",
        "memory_size": 512,
        "timeout": 300,
        "runtime": "python3.13",
        "filename": "../../../build/blackarrow-inventory.zip",
        "source_code_hash": "unchanged-test-hash",
        "tags": tags.copy(),
        "tags_all": tags.copy(),
    }

    after = copy.deepcopy(before)
    after["tags"][TAG_KEY] = TAG_VALUE
    after["tags_all"][TAG_KEY] = TAG_VALUE

    return {
        "format_version": "1.2",
        "terraform_version": TF_VERSION,
        "applyable": True,
        "complete": True,
        "errored": False,
        "resource_changes": [
            {
                "address": TARGET,
                "mode": "managed",
                "type": "aws_lambda_function",
                "change": {
                    "actions": ["update"],
                    "before": before,
                    "after": after,
                    "after_unknown": {},
                },
            }
        ],
        "resource_drift": [],
        "output_changes": {},
        "checks": [],
    }


class DeploymentPlanTests(unittest.TestCase):
    """Verify authorized and unauthorized deployment scenarios."""

    def setUp(self):
        self.plan = valid_plan()
        self.resource = self.plan["resource_changes"][0]
        self.change = self.resource["change"]
        self.after = self.change["after"]

    def assert_rejected(self):
        with self.assertRaises(PlanValidationError):
            validate_plan(self.plan)

    def test_authorized_tag_update(self):
        validate_plan(self.plan)

    def test_additional_tag(self):
        self.after["tags"]["Unauthorized"] = "true"
        self.assert_rejected()

    def test_existing_tag_removed(self):
        del self.after["tags"]["Owner"]
        self.assert_rejected()

    def test_existing_tag_modified(self):
        self.after["tags"]["Owner"] = "Unauthorized"
        self.assert_rejected()

    def test_incorrect_validation_value(self):
        self.after["tags"][TAG_KEY] = "unauthorized"
        self.assert_rejected()

    def test_incorrect_tags_all_value(self):
        self.after["tags_all"][TAG_KEY] = "unauthorized"
        self.assert_rejected()

    def test_existing_validation_tag(self):
        self.change["before"]["tags"][TAG_KEY] = "previous"
        self.assert_rejected()

    def test_memory_change(self):
        self.after["memory_size"] = 1024
        self.assert_rejected()

    def test_timeout_change(self):
        self.after["timeout"] = 600
        self.assert_rejected()

    def test_runtime_change(self):
        self.after["runtime"] = "python3.12"
        self.assert_rejected()

    def test_source_code_change(self):
        self.after["source_code_hash"] = "different-hash"
        self.assert_rejected()

    def test_filename_change(self):
        self.after["filename"] = "different-package.zip"
        self.assert_rejected()

    def test_wrong_resource_address(self):
        self.resource["address"] = "module.iam.aws_iam_role.example"
        self.assert_rejected()

    def test_wrong_resource_type(self):
        self.resource["type"] = "aws_iam_role"
        self.assert_rejected()

    def test_additional_resource_update(self):
        additional = copy.deepcopy(self.resource)
        additional["address"] = "module.iam.aws_iam_role.example"
        self.plan["resource_changes"].append(additional)
        self.assert_rejected()

    def test_resource_creation(self):
        self.change["actions"] = ["create"]
        self.assert_rejected()

    def test_resource_deletion(self):
        self.change["actions"] = ["delete"]
        self.assert_rejected()

    def test_resource_replacement(self):
        self.change["actions"] = ["delete", "create"]
        self.assert_rejected()

    def test_no_op_plan(self):
        self.change["actions"] = ["no-op"]
        self.assert_rejected()

    def test_unknown_attribute(self):
        self.change["after_unknown"] = {"memory_size": True}
        self.assert_rejected()

    def test_nested_unknown_attribute(self):
        self.change["after_unknown"] = {
            "environment": [{"variables": {"UNKNOWN": True}}]
        }
        self.assert_rejected()

    def test_resource_drift(self):
        self.plan["resource_drift"] = [{"change": {"actions": ["update"]}}]
        self.assert_rejected()

    def test_output_change(self):
        self.plan["output_changes"] = {"example": {"actions": ["update"]}}
        self.assert_rejected()

    def test_incomplete_plan(self):
        self.plan["complete"] = False
        self.assert_rejected()

    def test_non_applyable_plan(self):
        self.plan["applyable"] = False
        self.assert_rejected()

    def test_errored_plan(self):
        self.plan["errored"] = True
        self.assert_rejected()

    def test_wrong_terraform_version(self):
        self.plan["terraform_version"] = "1.0.0"
        self.assert_rejected()

    def test_unsupported_format(self):
        self.plan["format_version"] = "2.0"
        self.assert_rejected()

    def test_resource_move(self):
        self.resource["previous_address"] = "previous.resource"
        self.assert_rejected()

    def test_resource_import(self):
        self.change["importing"] = {"id": "example"}
        self.assert_rejected()

    def test_deferred_change(self):
        self.plan["deferred_changes"] = [{"reason": "unknown"}]
        self.assert_rejected()

    def test_failed_terraform_check(self):
        self.plan["checks"] = [{"status": "fail"}]
        self.assert_rejected()


if __name__ == "__main__":
    unittest.main(verbosity=2)
