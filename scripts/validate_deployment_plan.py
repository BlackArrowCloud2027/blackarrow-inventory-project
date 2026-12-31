"""Validate the Phase 15.12 controlled Lambda deployment plan."""

import json
import sys

TARGET = "module.lambda.aws_lambda_function.inventory"
TAG_KEY = "DeploymentValidation"
TAG_VALUE = "phase15-12-validation"
TF_VERSION = "1.17.3"


class PlanValidationError(Exception):
    """Raised when a deployment plan violates its authorized scope."""


def require(condition, message):
    if not condition:
        raise PlanValidationError(message)


def has_unknown(value):
    """Recursively detect unknown plan attributes."""
    if isinstance(value, dict):
        return any(has_unknown(item) for item in value.values())
    if isinstance(value, list):
        return any(has_unknown(item) for item in value)
    return value is True


def validate_tags(before, after, attribute):
    old_tags = before.get(attribute)
    new_tags = after.get(attribute)

    require(
        isinstance(old_tags, dict) and isinstance(new_tags, dict),
        f"Invalid {attribute} structure",
    )

    require(
        TAG_KEY not in old_tags,
        f"Validation tag already exists in {attribute}",
    )

    expected = {**old_tags, TAG_KEY: TAG_VALUE}

    require(
        new_tags == expected,
        f"Unauthorized modification to {attribute}",
    )


def validate_plan(plan):
    """Accept only the explicitly authorized Lambda tag update."""
    require(
        plan.get("terraform_version") == TF_VERSION,
        "Unexpected Terraform version",
    )

    require(
        str(plan.get("format_version", "")).split(".")[0] == "1",
        "Unsupported plan format",
    )

    require(
        plan.get("applyable") is True,
        "Plan is not applyable",
    )

    require(
        plan.get("complete") is True,
        "Plan is incomplete",
    )

    require(
        plan.get("errored") is False,
        "Plan contains errors",
    )

    require(
        not plan.get("deferred_changes"),
        "Deferred changes detected",
    )

    changes = plan.get("resource_changes")

    require(
        isinstance(changes, list),
        "Resource changes missing",
    )

    for entry in changes:
        require(
            entry.get("previous_address") is None,
            "Resource move detected",
        )
        require(
            not entry.get("change", {}).get("importing"),
            "Resource import detected",
        )

    active_changes = [
        entry for entry in changes if entry["change"]["actions"] != ["no-op"]
    ]

    require(
        len(active_changes) == 1,
        "Expected exactly one resource change",
    )

    target = active_changes[0]

    require(
        target.get("address") == TARGET,
        "Unexpected resource address",
    )

    require(
        target.get("mode") == "managed" and target.get("type") == "aws_lambda_function",
        "Unexpected resource type",
    )

    change = target["change"]

    require(
        change["actions"] == ["update"],
        "Only an in-place update is permitted",
    )

    require(
        not has_unknown(change.get("after_unknown", {})),
        "Unknown target resource attributes detected",
    )

    require(
        not change.get("replace_paths"),
        "Replacement attributes detected",
    )

    before = change.get("before")
    after = change.get("after")

    require(
        isinstance(before, dict) and isinstance(after, dict),
        "Missing resource attribute values",
    )

    fields = {
        key
        for key in set(before) | set(after)
        if key not in before or key not in after or before[key] != after[key]
    }

    require(
        fields == {"tags", "tags_all"},
        "Unexpected Lambda attribute changes",
    )

    validate_tags(before, after, "tags")
    validate_tags(before, after, "tags_all")

    for entry in plan.get("resource_drift", []):
        require(
            entry["change"]["actions"] == ["no-op"],
            "Resource drift detected",
        )

    for output in plan.get("output_changes", {}).values():
        require(
            output["actions"] == ["no-op"],
            "Root output change detected",
        )

    for check in plan.get("checks") or []:
        require(
            check.get("status") == "pass",
            "Terraform check not passed",
        )


def main():
    try:
        plan = json.load(sys.stdin)
        validate_plan(plan)
    except PlanValidationError as error:
        print(f"FAIL: {error}", file=sys.stderr)
        return 1
    except (ValueError, TypeError, KeyError, AttributeError) as error:
        print(
            f"FAIL: Plan processing error ({type(error).__name__})",
            file=sys.stderr,
        )
        return 1

    print("PASS: Terraform plan metadata")
    print("PASS: Exactly one authorized Lambda update")
    print("PASS: Only tags and tags_all modified")
    print("PASS: Existing tags preserved")
    print("PASS: Authorized deployment validation tag")
    print("PASS: No unknown target attributes")
    print("PASS: No resource drift or output changes")
    print("PASS: Controlled deployment plan accepted")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
