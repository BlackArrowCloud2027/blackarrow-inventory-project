SEVERITY_ORDER = {
    "CRITICAL": 0,
    "HIGH": 1,
    "MEDIUM": 2,
    "LOW": 3,
    "INFORMATIONAL": 4,
}


FINDING_RULES = {
    "Stopped instance - review necessity": (
        "FIN-001",
        "MEDIUM",
        "FinOps",
        "Review business requirements and associated storage costs.",
    ),
    "Unattached EBS volume - review necessity": (
        "FIN-002",
        "MEDIUM",
        "FinOps",
        (
            "Validate ownership, dependencies and retention requirements "
            "before considering volume removal."
        ),
    ),
    "Review migration from gp2 to gp3": (
        "FIN-003",
        "LOW",
        "FinOps",
        "Evaluate gp3 pricing, IOPS and throughput requirements.",
    ),
    "Stopped RDS instance - review necessity": (
        "FIN-004",
        "MEDIUM",
        "FinOps",
        "Review database requirements and continuing storage costs.",
    ),
    "EBS volume is not encrypted": (
        "SEC-001",
        "HIGH",
        "Security",
        "Evaluate migration to encrypted EBS storage.",
    ),
    "RDS storage is not encrypted": (
        "SEC-002",
        "HIGH",
        "Security",
        "Evaluate migration to an encrypted database.",
    ),
    "RDS instance is publicly accessible": (
        "SEC-003",
        "HIGH",
        "Security",
        "Review security groups, routing and public accessibility.",
    ),
    "Bucket policy is classified as public": (
        "SEC-004",
        "HIGH",
        "Security",
        "Review bucket policy and effective public access controls.",
    ),
    "Bucket-level public access block is incomplete": (
        "SEC-005",
        "MEDIUM",
        "Security",
        "Review bucket and account-level public access block settings.",
    ),
    "Default encryption configuration requires review": (
        "SEC-006",
        "MEDIUM",
        "Security",
        "Verify the bucket default encryption configuration.",
    ),
    "Encryption type is outside project policy": (
        "SEC-007",
        "MEDIUM",
        "Security",
        "Review encryption requirements and approved algorithms.",
    ),
    "Missing required tags": (
        "GOV-001",
        "MEDIUM",
        "Governance",
        "Apply missing required tags after confirming resource ownership.",
    ),
    "Automated backups are disabled": (
        "GOV-002",
        "HIGH",
        "Governance",
        "Review recovery requirements and enable appropriate backups.",
    ),
    "Backup retention is below project policy": (
        "GOV-003",
        "MEDIUM",
        "Governance",
        "Review backup retention against organizational requirements.",
    ),
    "Deletion protection is disabled": (
        "GOV-004",
        "MEDIUM",
        "Governance",
        "Evaluate deletion protection requirements.",
    ),
    "Single-AZ deployment - review availability requirements": (
        "GOV-005",
        "MEDIUM",
        "Governance",
        "Evaluate Multi-AZ deployment against availability requirements.",
    ),
    "Bucket versioning is not enabled": (
        "GOV-006",
        "MEDIUM",
        "Governance",
        "Evaluate versioning and associated retention costs.",
    ),
    "No enabled lifecycle rules - review storage governance": (
        "FIN-005",
        "MEDIUM",
        "FinOps",
        "Evaluate lifecycle transitions, expiration and retention policies.",
    ),
    "Server access logging is not enabled": (
        "GOV-007",
        "LOW",
        "Governance",
        "Review server access logging and alternative audit controls.",
    ),
    "Cluster-managed database - cluster-level review required": (
        "INFO-001",
        "INFORMATIONAL",
        "Governance",
        "Perform a separate cluster-level configuration assessment.",
    ),
}


def classify_finding(message):
    if message.startswith("Unable to evaluate"):
        return {
            "finding_id": "INFO-002",
            "severity": "INFORMATIONAL",
            "category": "Assessment Coverage",
            "recommendation": ("Review IAM permissions and repeat the assessment."),
        }

    rule = FINDING_RULES.get(message)

    if rule is None:
        return {
            "finding_id": "INFO-999",
            "severity": "INFORMATIONAL",
            "category": "Unclassified",
            "recommendation": ("Review the finding and update the rules catalog."),
        }

    finding_id, severity, category, recommendation = rule

    return {
        "finding_id": finding_id,
        "severity": severity,
        "category": category,
        "recommendation": recommendation,
    }
