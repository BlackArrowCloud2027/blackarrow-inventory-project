import os

PROJECT_NAME = "blackarrow-inventory-project"

AWS_REGION = os.getenv(
    "AWS_DEFAULT_REGION",
    "us-east-1"
)

REQUIRED_TAGS = [
    "Name",
    "Environment",
    "Owner",
    "CostCenter"
]

REPORT_DIRECTORY = "reports"

REPORT_BUCKET = os.getenv(
    "REPORT_BUCKET",
    ""
)