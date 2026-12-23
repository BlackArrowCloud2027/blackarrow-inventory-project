import unittest

from src.analysis.engine import analyze_inventory
from src.analysis.regional import (
    analyze_regional_inventory,
    calculate_percentage,
    group_resources_by_region,
)


def build_test_inventory():
    """Create a deterministic multi-region inventory."""

    return [
        {
            "resource_type": "EBS",
            "resource_id": "vol-east-001",
            "name": "East Storage",
            "region": "us-east-1",
            "volume_type": "gp3",
            "size_gb": 100,
            "state": "available",
            "attachment_count": 0,
            "estimated_monthly_storage_cost_usd": 8.0,
            "tag_compliant": True,
            "missing_tags": [],
            "owner": "Cloud Engineering",
            "cost_center": "IT-100",
            "findings": ["Unattached EBS volume - review necessity"],
        },
        {
            "resource_type": "EC2",
            "resource_id": "i-east-001",
            "name": "East Compute",
            "region": "us-east-1",
            "state": "stopped",
            "tag_compliant": False,
            "missing_tags": ["Owner", "CostCenter"],
            "owner": "",
            "cost_center": "",
            "findings": [
                "Stopped instance - review necessity",
                "Missing required tags",
            ],
        },
        {
            "resource_type": "EBS",
            "resource_id": "vol-west-001",
            "name": "West Storage",
            "region": "us-west-2",
            "volume_type": "gp3",
            "size_gb": 200,
            "state": "available",
            "attachment_count": 0,
            "estimated_monthly_storage_cost_usd": None,
            "tag_compliant": True,
            "missing_tags": [],
            "owner": "Cloud Engineering",
            "cost_center": "IT-200",
            "findings": ["Unattached EBS volume - review necessity"],
        },
        {
            "resource_type": "S3",
            "resource_id": "test-europe-bucket",
            "name": "Europe Bucket",
            "region": "eu-west-1",
            "tag_compliant": True,
            "missing_tags": [],
            "owner": "Security",
            "cost_center": "IT-300",
            "findings": [],
        },
        {
            "resource_type": "S3",
            "resource_id": "test-unknown-bucket",
            "name": "Unknown Location Bucket",
            "region": None,
            "tag_compliant": None,
            "missing_tags": [],
            "owner": "",
            "cost_center": "",
            "findings": ["Unable to evaluate location - access denied"],
        },
    ]


class RegionalAnalysisTests(unittest.TestCase):
    """Validate regional governance and FinOps analysis."""

    def setUp(self):
        self.inventory = build_test_inventory()

        self.analysis = analyze_inventory(self.inventory)

        self.regional = analyze_regional_inventory(
            inventory=self.inventory,
            findings=self.analysis["findings"],
            opportunities=self.analysis["finops"]["opportunities"],
            selected_regions=[
                "us-east-1",
                "us-east-2",
                "us-west-2",
            ],
        )

    def test_resource_grouping(self):
        """Verify resources are grouped by region."""

        grouped = group_resources_by_region(self.inventory)

        self.assertEqual(
            len(grouped["us-east-1"]),
            2,
        )
        self.assertEqual(
            len(grouped["us-west-2"]),
            1,
        )
        self.assertEqual(
            len(grouped["eu-west-1"]),
            1,
        )
        self.assertEqual(
            len(grouped["Unknown"]),
            1,
        )

    def test_regional_resource_counts(self):
        """Verify regional resource counts."""

        self.assertEqual(
            self.regional["us-east-1"]["total_resources"],
            2,
        )

        self.assertEqual(
            self.regional["us-east-1"]["resource_counts"],
            {"EBS": 1, "EC2": 1},
        )

    def test_regional_findings(self):
        """Verify regional governance findings."""

        governance = self.regional["us-east-1"]["governance"]

        self.assertEqual(
            governance["total_findings"],
            3,
        )

        self.assertEqual(
            governance["severity_counts"]["MEDIUM"],
            3,
        )

    def test_regional_tag_compliance(self):
        """Verify regional tag compliance."""

        tagging = self.regional["us-east-1"]["tag_compliance"]

        self.assertEqual(
            tagging["compliant_resources"],
            1,
        )
        self.assertEqual(
            tagging["noncompliant_resources"],
            1,
        )
        self.assertEqual(
            tagging["compliance_percentage"],
            50.0,
        )
        self.assertEqual(
            tagging["assessment_coverage_percentage"],
            100.0,
        )
        self.assertEqual(
            tagging["missing_tag_counts"]["Owner"],
            1,
        )

    def test_regional_finops(self):
        """Verify known regional costs and savings."""

        finops = self.regional["us-east-1"]["finops"]

        self.assertEqual(
            finops["estimated_monthly_ebs_storage_cost_usd"],
            8.0,
        )

        self.assertEqual(
            finops["estimated_monthly_savings_usd"],
            8.0,
        )

        self.assertEqual(
            finops["estimated_annual_savings_usd"],
            96.0,
        )

        self.assertEqual(
            finops["pricing_coverage_percentage"],
            100.0,
        )

    def test_unpriced_regional_resources(self):
        """Verify missing pricing remains visible."""

        finops = self.regional["us-west-2"]["finops"]

        self.assertEqual(
            finops["unpriced_ebs_volumes"],
            1,
        )

        self.assertEqual(
            finops["unpriced_opportunities"],
            1,
        )

        self.assertEqual(
            finops["pricing_coverage_percentage"],
            0.0,
        )

    def test_unknown_region(self):
        """Verify unknown locations remain unknown."""

        unknown = self.regional["Unknown"]

        self.assertEqual(
            unknown["total_resources"],
            1,
        )

        self.assertEqual(
            unknown["tag_compliance"]["unknown_resources"],
            1,
        )

        self.assertIsNone(unknown["tag_compliance"]["compliance_percentage"])

    def test_empty_selected_region(self):
        """Verify selected empty regions are retained."""

        empty = self.regional["us-east-2"]

        self.assertEqual(
            empty["total_resources"],
            0,
        )

        self.assertIsNone(empty["tag_compliance"]["compliance_percentage"])

        self.assertIsNone(empty["finops"]["pricing_coverage_percentage"])

    def test_account_wide_s3_region(self):
        """Verify S3 outside regional scope is retained."""

        self.assertIn(
            "eu-west-1",
            self.regional,
        )

        self.assertEqual(
            self.regional["eu-west-1"]["resource_counts"],
            {"S3": 1},
        )

    def test_regional_ownership(self):
        """Verify regional resource ownership."""

        ownership = self.regional["us-east-1"]["ownership"]

        self.assertEqual(
            ownership["Cloud Engineering"],
            1,
        )

        self.assertEqual(
            ownership["Unassigned"],
            1,
        )

    def test_regional_cost_centers(self):
        """Verify regional cost-center distribution."""

        cost_centers = self.regional["us-east-1"]["cost_centers"]

        self.assertEqual(
            cost_centers["IT-100"],
            1,
        )

        self.assertEqual(
            cost_centers["Unassigned"],
            1,
        )

    def test_global_resource_reconciliation(self):
        """Verify regional counts match global inventory."""

        regional_total = sum(
            region["total_resources"] for region in self.regional.values()
        )

        self.assertEqual(
            regional_total,
            self.analysis["total_resources"],
        )

    def test_global_findings_reconciliation(self):
        """Verify regional findings match global findings."""

        regional_total = sum(
            region["governance"]["total_findings"] for region in self.regional.values()
        )

        self.assertEqual(
            regional_total,
            self.analysis["total_findings"],
        )

    def test_global_finops_reconciliation(self):
        """Verify regional savings match global savings."""

        regional_savings = sum(
            region["finops"]["estimated_monthly_savings_usd"]
            for region in self.regional.values()
        )

        self.assertAlmostEqual(
            regional_savings,
            self.analysis["finops"]["estimated_monthly_savings_usd"],
            places=2,
        )

    def test_empty_inventory(self):
        """Verify empty inventory analysis."""

        self.assertEqual(
            analyze_regional_inventory([], [], []),
            {},
        )

    def test_percentage_calculation(self):
        """Verify percentage calculation edge cases."""

        self.assertIsNone(calculate_percentage(0, 0))

        self.assertEqual(
            calculate_percentage(0, 10),
            0.0,
        )

        self.assertEqual(
            calculate_percentage(2, 3),
            66.67,
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
