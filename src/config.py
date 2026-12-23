import os

PROJECT_NAME = "blackarrow-inventory-project"

AWS_REGION = os.getenv("AWS_DEFAULT_REGION", "us-east-1")


# ---------------------------------------------------------
# MULTI-REGION INVENTORY CONFIGURATION
# ---------------------------------------------------------

MULTI_REGION_ENABLED = (
    os.getenv("MULTI_REGION_ENABLED", "false").strip().lower() == "true"
)

AWS_INCLUDED_REGIONS = [
    region.strip()
    for region in os.getenv("AWS_INCLUDED_REGIONS", "").split(",")
    if region.strip()
]

AWS_EXCLUDED_REGIONS = [
    region.strip()
    for region in os.getenv("AWS_EXCLUDED_REGIONS", "").split(",")
    if region.strip()
]

AWS_ENABLED_REGION_STATUSES = (
    "opt-in-not-required",
    "opted-in",
)


REQUIRED_TAGS = ["Name", "Environment", "Owner", "CostCenter"]

# Report generation configuration
REPORT_DIRECTORY = os.getenv("REPORT_DIRECTORY", "reports")
REPORT_SCHEMA_VERSION = "1.1"

REPORT_BUCKET = os.getenv("REPORT_BUCKET", "")

# ---------------------------------------------------------
# AWS LAMBDA AND S3 REPORT PUBLICATION
# ---------------------------------------------------------

REPORT_PREFIX = os.getenv(
    "REPORT_PREFIX",
    "inventory",
).strip("/")

LAMBDA_REPORT_DIRECTORY = os.getenv(
    "LAMBDA_REPORT_DIRECTORY",
    "/tmp/blackarrow-reports",
)
# Illustrative EBS storage pricing for us-east-1
# Estimated USD per GB per month

EBS_STORAGE_PRICING = {
    "us-east-1": {
        "gp3": 0.080,
        "gp2": 0.100,
        "io1": 0.125,
        "io2": 0.125,
        "st1": 0.045,
        "sc1": 0.015,
        "standard": 0.050,
    }
}
# RDS configuration
RDS_MIN_BACKUP_RETENTION_DAYS = 7
# S3 governance configuration
S3_REQUIRE_VERSIONING = True
S3_REQUIRE_LIFECYCLE = True
S3_REQUIRE_ACCESS_LOGGING = True
S3_REQUIRE_PUBLIC_ACCESS_BLOCK = True

S3_APPROVED_ENCRYPTION_TYPES = [
    "AES256",
    "aws:kms",
    "aws:kms:dsse",
]
