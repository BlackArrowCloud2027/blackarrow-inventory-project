"""Offline regression tests for the governance and FinOps analysis engine."""

import unittest
from copy import deepcopy
from datetime import datetime, timedelta

from src.analysis.engine import (
    analyze_findings,
    analyze_finops,
    analyze_inventory,
    analyze_ownership,
    analyze_tag_compliance,
)


def volume(resource_id="vol-example", **overrides):
    """Synthetic EBS resource using the collector's normalized schema."""
    resource = {
        "resource_type": "EBS",
        "resource_id": resource_id,
        "region": "us-east-1",
        "volume_type": "gp2",
        "size_gb": 100,
        "state": "in-use",
        "attachment_count": 1,
        "estimated_monthly_storage_cost_usd": 10.0,
    }
    resource.update(overrides)
    return resource


class FinOpsEngineTests(unittest.TestCase):
    def test_attached_gp2_migration_savings(self):
        result = analyze_finops([volume()])
        self.assertEqual(result["estimated_monthly_ebs_storage_cost_usd"], 10.0)
        self.assertEqual(result["estimated_monthly_savings_usd"], 2.0)
        self.assertEqual(result["estimated_annual_savings_usd"], 24.0)
        self.assertEqual(result["unpriced_ebs_volumes"], 0)
        self.assertEqual(result["unpriced_opportunities"], 0)
        self.assertEqual(result["opportunity_count"], 1)
        self.assertEqual(
            result["opportunities"],
            [
                {
                    "opportunity_id": "FIN-003",
                    "resource_id": "vol-example",
                    "region": "us-east-1",
                    "recommendation": "Evaluate migration from gp2 to gp3.",
                    "estimated_monthly_savings_usd": 2.0,
                    "estimated_annual_savings_usd": 24.0,
                }
            ],
        )

    def test_unattached_gp2_removal_does_not_double_count_migration(self):
        result = analyze_finops([volume(state="available", attachment_count=0)])
        self.assertEqual(result["opportunity_count"], 1)
        self.assertEqual(result["opportunities"][0]["opportunity_id"], "FIN-002")
        self.assertEqual(result["estimated_monthly_savings_usd"], 10.0)
        self.assertEqual(result["estimated_annual_savings_usd"], 120.0)

    def test_migration_savings_never_negative(self):
        for current_cost in (0.0, 7.0, 8.0):
            with self.subTest(current_cost=current_cost):
                result = analyze_finops(
                    [volume(estimated_monthly_storage_cost_usd=current_cost)]
                )
                self.assertEqual(result["opportunity_count"], 1)
                opportunity = result["opportunities"][0]
                self.assertEqual(opportunity["estimated_monthly_savings_usd"], 0.0)
                self.assertEqual(opportunity["estimated_annual_savings_usd"], 0.0)
                self.assertEqual(result["unpriced_opportunities"], 0)
                self.assertEqual(result["estimated_monthly_savings_usd"], 0.0)

    def test_missing_current_price_preserves_unknown_migration_savings(self):
        result = analyze_finops([volume(estimated_monthly_storage_cost_usd=None)])
        self.assertEqual(result["unpriced_ebs_volumes"], 1)
        self.assertEqual(result["unpriced_opportunities"], 1)
        self.assertEqual(result["opportunity_count"], 1)
        self.assertIsNone(result["opportunities"][0]["estimated_monthly_savings_usd"])
        self.assertIsNone(result["opportunities"][0]["estimated_annual_savings_usd"])
        self.assertEqual(result["estimated_monthly_savings_usd"], 0.0)

    def test_missing_target_price_preserves_unknown_migration_savings(self):
        result = analyze_finops([volume(region="us-west-2")])
        self.assertEqual(result["estimated_monthly_ebs_storage_cost_usd"], 10.0)
        self.assertEqual(result["unpriced_ebs_volumes"], 0)
        self.assertEqual(result["unpriced_opportunities"], 1)
        self.assertIsNone(result["opportunities"][0]["estimated_monthly_savings_usd"])
        self.assertIsNone(result["opportunities"][0]["estimated_annual_savings_usd"])

    def test_unknown_removal_cost_is_not_zero_savings(self):
        result = analyze_finops(
            [
                volume(
                    state="available",
                    attachment_count=0,
                    estimated_monthly_storage_cost_usd=None,
                )
            ]
        )
        self.assertEqual(result["unpriced_ebs_volumes"], 1)
        self.assertEqual(result["unpriced_opportunities"], 1)
        self.assertEqual(result["opportunities"][0]["opportunity_id"], "FIN-002")
        self.assertIsNone(result["opportunities"][0]["estimated_monthly_savings_usd"])
        self.assertIsNone(result["opportunities"][0]["estimated_annual_savings_usd"])

    def test_attached_gp3_and_non_ebs_are_not_migration_opportunities(self):
        result = analyze_finops(
            [
                volume(volume_type="gp3", estimated_monthly_storage_cost_usd=8.0),
                {"resource_type": "EC2", "estimated_monthly_storage_cost_usd": 99.0},
            ]
        )
        self.assertEqual(result["estimated_monthly_ebs_storage_cost_usd"], 8.0)
        self.assertEqual(result["opportunities"], [])
        self.assertEqual(result["opportunity_count"], 0)
        self.assertEqual(result["estimated_monthly_savings_usd"], 0.0)

    def test_removal_requires_available_state_and_zero_attachments(self):
        for state, count in (("available", 1), ("in-use", 0), ("unknown", 0)):
            with self.subTest(state=state, count=count):
                result = analyze_finops([volume(state=state, attachment_count=count)])
                self.assertEqual(result["opportunity_count"], 1)
                self.assertEqual(
                    result["opportunities"][0]["opportunity_id"], "FIN-003"
                )

    def test_mixed_portfolio_totals_and_opportunity_order(self):
        inventory = [
            volume(
                "unknown", region="us-west-2", estimated_monthly_storage_cost_usd=None
            ),
            volume("zero", estimated_monthly_storage_cost_usd=8.0),
            volume("migration"),
            volume("removal", state="available", attachment_count=0),
            volume(
                "retained", volume_type="gp3", estimated_monthly_storage_cost_usd=8.0
            ),
        ]
        result = analyze_finops(inventory)
        self.assertEqual(result["estimated_monthly_ebs_storage_cost_usd"], 36.0)
        self.assertEqual(result["estimated_monthly_savings_usd"], 12.0)
        self.assertEqual(result["estimated_annual_savings_usd"], 144.0)
        self.assertEqual(result["unpriced_ebs_volumes"], 1)
        self.assertEqual(result["unpriced_opportunities"], 1)
        self.assertEqual(result["opportunity_count"], 4)
        self.assertEqual(
            [item["resource_id"] for item in result["opportunities"]],
            ["removal", "migration", "zero", "unknown"],
        )
        self.assertEqual(
            [item["estimated_monthly_savings_usd"] for item in result["opportunities"]],
            [10.0, 2.0, 0.0, None],
        )
        self.assertIn(
            "Excludes IOPS, throughput, snapshots, discounts", result["estimate_scope"]
        )

    def test_monthly_and_annual_migration_rounding(self):
        result = analyze_finops(
            [volume(size_gb=3, estimated_monthly_storage_cost_usd=0.30)]
        )
        self.assertEqual(result["estimated_monthly_savings_usd"], 0.06)
        self.assertEqual(result["estimated_annual_savings_usd"], 0.72)
        self.assertEqual(
            result["opportunities"][0]["estimated_annual_savings_usd"], 0.72
        )

    def test_empty_inventory_has_no_estimates_or_opportunities(self):
        result = analyze_finops([])
        for key in (
            "estimated_monthly_ebs_storage_cost_usd",
            "estimated_monthly_savings_usd",
            "estimated_annual_savings_usd",
            "unpriced_ebs_volumes",
            "unpriced_opportunities",
            "opportunity_count",
        ):
            with self.subTest(key=key):
                self.assertEqual(result[key], 0)
        self.assertEqual(result["opportunities"], [])


class GovernanceEngineTests(unittest.TestCase):
    def test_findings_sorted_by_severity_rule_and_resource_id(self):
        inventory = [
            {
                "resource_id": "z",
                "findings": ["Missing required tags", "EBS volume is not encrypted"],
            },
            {
                "resource_id": "a",
                "owner": "Platform",
                "findings": [
                    "EBS volume is not encrypted",
                    "Stopped instance - review necessity",
                ],
            },
            {
                "findings": [
                    "EBS volume is not encrypted",
                    "Unrecognized synthetic finding",
                ]
            },
        ]
        results = analyze_findings(inventory)
        self.assertEqual(
            [(item["finding_id"], item["resource_id"]) for item in results],
            [
                ("SEC-001", None),
                ("SEC-001", "a"),
                ("SEC-001", "z"),
                ("FIN-001", "a"),
                ("GOV-001", "z"),
                ("INFO-999", None),
            ],
        )
        self.assertEqual(results[0]["owner"], "Unassigned")
        self.assertEqual(results[1]["owner"], "Platform")

    def test_tag_compliance_excludes_unknown_from_evaluated_denominator(self):
        result = analyze_tag_compliance(
            [
                {"tag_compliant": True},
                {"tag_compliant": False, "missing_tags": ["Owner", "CostCenter"]},
                {"tag_compliant": False, "missing_tags": ["Owner"]},
                {"tag_compliant": None, "missing_tags": ["Name"]},
            ]
        )
        self.assertEqual(
            result,
            {
                "total_resources": 4,
                "evaluated_resources": 3,
                "compliant_resources": 1,
                "noncompliant_resources": 2,
                "unknown_resources": 1,
                "compliance_percentage": 33.33,
                "assessment_coverage_percentage": 75.0,
                "missing_tag_counts": {
                    "Name": 0,
                    "Environment": 0,
                    "Owner": 2,
                    "CostCenter": 1,
                },
            },
        )

    def test_no_evaluated_tags_preserves_undefined_compliance(self):
        for inventory, coverage in (([], None), ([{"tag_compliant": None}], 0.0)):
            with self.subTest(inventory=inventory):
                result = analyze_tag_compliance(inventory)
                self.assertIsNone(result["compliance_percentage"])
                self.assertEqual(result["assessment_coverage_percentage"], coverage)

    def test_ownership_cost_aggregation_and_unassigned_values(self):
        inventory = [
            volume(owner=" Platform ", estimated_monthly_storage_cost_usd=10.25),
            volume(owner="Platform", estimated_monthly_storage_cost_usd=2.10),
            volume(owner="Platform", estimated_monthly_storage_cost_usd=None),
            {"resource_type": "EC2", "owner": "Platform"},
            {"resource_type": "S3", "owner": "  "},
            {"resource_type": "RDS", "owner": 123},
            {"resource_type": "EC2"},
        ]
        result = analyze_ownership(inventory, "owner")
        self.assertEqual(list(result), ["Platform", "Unassigned"])
        self.assertEqual(
            result["Platform"],
            {
                "resource_count": 4,
                "estimated_ebs_storage_cost_usd": 12.35,
                "unpriced_ebs_volumes": 1,
            },
        )
        self.assertEqual(
            result["Unassigned"],
            {
                "resource_count": 3,
                "estimated_ebs_storage_cost_usd": 0.0,
                "unpriced_ebs_volumes": 0,
            },
        )

    def test_consolidated_analysis_preserves_input_and_reconciles_totals(self):
        inventory = [
            volume(
                owner="Platform",
                cost_center="Engineering",
                tag_compliant=True,
                findings=["Review migration from gp2 to gp3"],
            ),
            {
                "resource_type": "S3",
                "tag_compliant": None,
                "findings": ["Unable to evaluate tags - access denied"],
            },
            {},
        ]
        before = deepcopy(inventory)
        result = analyze_inventory(inventory)
        self.assertEqual(inventory, before)
        self.assertEqual(result["total_resources"], 3)
        self.assertEqual(result["resource_counts"], {"EBS": 1, "S3": 1, "Unknown": 1})
        self.assertEqual(result["total_findings"], 2)
        self.assertEqual(
            result["severity_counts"],
            {
                "CRITICAL": 0,
                "HIGH": 0,
                "MEDIUM": 0,
                "LOW": 1,
                "INFORMATIONAL": 1,
            },
        )
        self.assertEqual(
            result["category_counts"], {"FinOps": 1, "Assessment Coverage": 1}
        )
        self.assertEqual(result["tag_compliance"]["unknown_resources"], 2)
        self.assertEqual(result["ownership"]["Platform"]["resource_count"], 1)
        self.assertEqual(
            result["cost_centers"]["Engineering"]["estimated_ebs_storage_cost_usd"],
            10.0,
        )
        self.assertEqual(result["finops"]["estimated_monthly_savings_usd"], 2.0)
        self.assertEqual(
            datetime.fromisoformat(result["generated_at"]).utcoffset(), timedelta(0)
        )


if __name__ == "__main__":
    unittest.main()
