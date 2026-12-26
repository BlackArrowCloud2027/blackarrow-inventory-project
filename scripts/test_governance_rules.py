"""Regression tests for the Black Arrow governance classification contract."""

import unittest

from src.analysis.rules import FINDING_RULES, SEVERITY_ORDER, classify_finding

# Expected public classification contract, independent of the production dictionary.
EXPECTED_RULES = {
    "Stopped instance - review necessity": ("FIN-001", "MEDIUM", "FinOps"),
    "Unattached EBS volume - review necessity": ("FIN-002", "MEDIUM", "FinOps"),
    "Review migration from gp2 to gp3": ("FIN-003", "LOW", "FinOps"),
    "Stopped RDS instance - review necessity": ("FIN-004", "MEDIUM", "FinOps"),
    "EBS volume is not encrypted": ("SEC-001", "HIGH", "Security"),
    "RDS storage is not encrypted": ("SEC-002", "HIGH", "Security"),
    "RDS instance is publicly accessible": ("SEC-003", "HIGH", "Security"),
    "Bucket policy is classified as public": ("SEC-004", "HIGH", "Security"),
    "Bucket-level public access block is incomplete": ("SEC-005", "MEDIUM", "Security"),
    "Default encryption configuration requires review": (
        "SEC-006",
        "MEDIUM",
        "Security",
    ),
    "Encryption type is outside project policy": ("SEC-007", "MEDIUM", "Security"),
    "Missing required tags": ("GOV-001", "MEDIUM", "Governance"),
    "Automated backups are disabled": ("GOV-002", "HIGH", "Governance"),
    "Backup retention is below project policy": ("GOV-003", "MEDIUM", "Governance"),
    "Deletion protection is disabled": ("GOV-004", "MEDIUM", "Governance"),
    "Single-AZ deployment - review availability requirements": (
        "GOV-005",
        "MEDIUM",
        "Governance",
    ),
    "Bucket versioning is not enabled": ("GOV-006", "MEDIUM", "Governance"),
    "No enabled lifecycle rules - review storage governance": (
        "FIN-005",
        "MEDIUM",
        "FinOps",
    ),
    "Server access logging is not enabled": ("GOV-007", "LOW", "Governance"),
    "Cluster-managed database - cluster-level review required": (
        "INFO-001",
        "INFORMATIONAL",
        "Governance",
    ),
}


class GovernanceRuleTests(unittest.TestCase):
    def test_catalog_has_expected_findings(self):
        self.assertEqual(set(FINDING_RULES), set(EXPECTED_RULES))

    def test_all_catalog_classifications(self):
        for message, (finding_id, severity, category) in EXPECTED_RULES.items():
            with self.subTest(message=message):
                result = classify_finding(message)
                self.assertEqual(
                    set(result),
                    {"finding_id", "severity", "category", "recommendation"},
                )
                self.assertEqual(result["finding_id"], finding_id)
                self.assertEqual(result["severity"], severity)
                self.assertEqual(result["category"], category)
                self.assertIsInstance(result["recommendation"], str)
                self.assertTrue(result["recommendation"].strip())
                self.assertEqual(result["recommendation"], FINDING_RULES[message][3])

    def test_severity_order(self):
        self.assertEqual(
            SEVERITY_ORDER,
            {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3, "INFORMATIONAL": 4},
        )

    def test_access_denied_is_assessment_coverage_not_noncompliance(self):
        for check in (
            "location",
            "tags",
            "encryption",
            "public_access_block",
            "policy",
            "versioning",
            "lifecycle",
            "logging",
        ):
            with self.subTest(check=check):
                self.assertEqual(
                    classify_finding(f"Unable to evaluate {check} - access denied"),
                    {
                        "finding_id": "INFO-002",
                        "severity": "INFORMATIONAL",
                        "category": "Assessment Coverage",
                        "recommendation": "Review IAM permissions and repeat the assessment.",
                    },
                )

    def test_unknown_findings_have_safe_informational_fallback(self):
        for message in (
            "Unrecognized synthetic finding",
            "",
            "unable to evaluate tags",
        ):
            with self.subTest(message=message):
                self.assertEqual(
                    classify_finding(message),
                    {
                        "finding_id": "INFO-999",
                        "severity": "INFORMATIONAL",
                        "category": "Unclassified",
                        "recommendation": "Review the finding and update the rules catalog.",
                    },
                )

    def test_classification_returns_independent_results(self):
        first = classify_finding("Missing required tags")
        first["severity"] = "CRITICAL"
        self.assertEqual(
            classify_finding("Missing required tags")["severity"], "MEDIUM"
        )


if __name__ == "__main__":
    unittest.main()
