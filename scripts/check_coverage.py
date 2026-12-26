"""Enforce Black Arrow coverage quality gates from a coverage.py JSON report."""

import argparse
import json
from pathlib import Path

MIN_STATEMENTS = 95
MIN_BRANCHES = 90
MIN_COMBINED = 95
COLLECTORS = ("ec2", "ebs", "rds", "s3")


def coverage_counts(summary):
    """Return validated statement and branch counts."""
    counts = tuple(
        summary[key]
        for key in (
            "covered_lines",
            "num_statements",
            "covered_branches",
            "num_branches",
        )
    )
    if any(type(value) is not int or value < 0 for value in counts):
        raise ValueError("Coverage counts must be nonnegative integers.")
    lines, total_lines, branches, total_branches = counts
    if lines > total_lines or branches > total_branches:
        raise ValueError("Covered counts exceed total counts.")
    if not total_lines or not total_branches:
        raise ValueError("Expected nonempty statement and branch measurements.")
    return counts


def check_report(report):
    """Return True only when all application and collector gates pass."""
    if report["meta"]["branch_coverage"] is not True:
        raise ValueError("Branch coverage must be enabled.")

    lines, total_lines, branches, total_branches = coverage_counts(report["totals"])
    gates = [
        ("Application statements", lines, total_lines, MIN_STATEMENTS),
        ("Application branches", branches, total_branches, MIN_BRANCHES),
        (
            "Application combined",
            lines + branches,
            total_lines + total_branches,
            MIN_COMBINED,
        ),
    ]

    files = {
        name.replace("\\", "/"): details for name, details in report["files"].items()
    }
    for collector in COLLECTORS:
        name = f"src/collectors/{collector}.py"
        if name not in files:
            raise ValueError(f"Missing collector coverage: {name}")
        covered, total, covered_branches, total_branches = coverage_counts(
            files[name]["summary"]
        )
        gates.extend(
            [
                (f"{collector.upper()} statements", covered, total, 100),
                (
                    f"{collector.upper()} branches",
                    covered_branches,
                    total_branches,
                    100,
                ),
            ]
        )

    passed = True
    for name, covered, total, minimum in gates:
        percentage = covered / total * 100
        meets_gate = covered * 100 >= minimum * total
        status = "PASS" if meets_gate else "FAIL"
        print(
            f"{status:4} | {name:24} | {percentage:6.2f}% "
            f"({covered}/{total}) | minimum {minimum}%"
        )
        passed = passed and meets_gate

    print("Coverage quality gates: " + ("PASSED" if passed else "FAILED"))
    return passed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "report",
        nargs="?",
        type=Path,
        default=Path("build/coverage/coverage.json"),
    )
    args = parser.parse_args()

    try:
        report = json.loads(args.report.read_text(encoding="utf-8-sig"))
        return 0 if check_report(report) else 1
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        print(f"Coverage quality gates: ERROR - {error}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
