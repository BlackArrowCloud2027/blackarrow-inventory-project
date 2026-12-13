import logging

from botocore.exceptions import BotoCoreError, ClientError

from src.config import (
    S3_APPROVED_ENCRYPTION_TYPES,
    S3_REQUIRE_ACCESS_LOGGING,
    S3_REQUIRE_LIFECYCLE,
    S3_REQUIRE_PUBLIC_ACCESS_BLOCK,
    S3_REQUIRE_VERSIONING,
)
from src.utils.tagging import evaluate_tag_compliance, normalize_tags

logger = logging.getLogger(__name__)


def get_bucket_configuration(
    client,
    operation,
    bucket_name,
    missing_codes=(),
):
    """Retrieve bucket configuration without hiding access errors."""

    try:
        response = getattr(client, operation)(Bucket=bucket_name)
        return response, "available"

    except ClientError as error:
        error_code = error.response["Error"]["Code"]

        if error_code in missing_codes:
            return {}, "not_configured"

        if error_code in (
            "AccessDenied",
            "403",
            "AllAccessDisabled",
        ):
            logger.warning(
                "Access denied: %s on %s",
                operation,
                bucket_name,
            )
            return {}, "access_denied"

        raise


def collect_s3_buckets(session, region):
    """Collect general-purpose S3 buckets across the account."""

    s3 = session.client("s3", region_name=region)
    inventory = []

    try:
        paginator = s3.get_paginator("list_buckets")

        for page in paginator.paginate():
            for bucket in page.get("Buckets", []):
                bucket_name = bucket["Name"]
                findings = []

                location, location_status = get_bucket_configuration(
                    s3,
                    "get_bucket_location",
                    bucket_name,
                )

                if location_status != "available":
                    bucket_region = None
                    bucket_client = s3
                else:
                    bucket_region = location.get("LocationConstraint") or "us-east-1"

                    if bucket_region == "EU":
                        bucket_region = "eu-west-1"

                    bucket_client = session.client(
                        "s3",
                        region_name=bucket_region,
                    )

                checks = {"location": location_status}

                # Resource tags
                tag_response, checks["tags"] = get_bucket_configuration(
                    bucket_client,
                    "get_bucket_tagging",
                    bucket_name,
                    ("NoSuchTagSet",),
                )

                tags = normalize_tags(tag_response.get("TagSet", []))

                compliance = evaluate_tag_compliance(tags)

                if checks["tags"] == "access_denied":
                    compliance = {
                        "compliant": None,
                        "missing_tags": [],
                    }

                # Encryption
                encryption, checks["encryption"] = get_bucket_configuration(
                    bucket_client,
                    "get_bucket_encryption",
                    bucket_name,
                    ("ServerSideEncryptionConfigurationNotFoundError",),
                )

                encryption_rules = encryption.get(
                    "ServerSideEncryptionConfiguration",
                    {},
                ).get("Rules", [])

                encryption_types = [
                    rule.get(
                        "ApplyServerSideEncryptionByDefault",
                        {},
                    ).get("SSEAlgorithm")
                    for rule in encryption_rules
                ]

                # Public access block
                public_access, checks["public_access_block"] = get_bucket_configuration(
                    bucket_client,
                    "get_public_access_block",
                    bucket_name,
                    ("NoSuchPublicAccessBlockConfiguration",),
                )

                public_access_config = public_access.get(
                    "PublicAccessBlockConfiguration",
                    {},
                )

                public_access_keys = [
                    "BlockPublicAcls",
                    "IgnorePublicAcls",
                    "BlockPublicPolicy",
                    "RestrictPublicBuckets",
                ]

                public_access_blocked = (
                    all(
                        public_access_config.get(key) is True
                        for key in public_access_keys
                    )
                    if checks["public_access_block"] != "access_denied"
                    else None
                )

                # Public bucket policy
                policy, checks["policy"] = get_bucket_configuration(
                    bucket_client,
                    "get_bucket_policy_status",
                    bucket_name,
                    ("NoSuchBucketPolicy",),
                )

                policy_public = (
                    policy.get("PolicyStatus", {}).get(
                        "IsPublic",
                        False,
                    )
                    if checks["policy"] != "access_denied"
                    else None
                )

                # Versioning
                versioning, checks["versioning"] = get_bucket_configuration(
                    bucket_client,
                    "get_bucket_versioning",
                    bucket_name,
                )

                versioning_status = (
                    versioning.get("Status", "Disabled")
                    if checks["versioning"] != "access_denied"
                    else None
                )

                # Lifecycle configuration
                lifecycle, checks["lifecycle"] = get_bucket_configuration(
                    bucket_client,
                    "get_bucket_lifecycle_configuration",
                    bucket_name,
                    ("NoSuchLifecycleConfiguration",),
                )

                lifecycle_rules = lifecycle.get("Rules", [])

                enabled_lifecycle_rules = [
                    rule for rule in lifecycle_rules if rule.get("Status") == "Enabled"
                ]

                # Server access logging
                logging_config, checks["logging"] = get_bucket_configuration(
                    bucket_client,
                    "get_bucket_logging",
                    bucket_name,
                )

                logging_enabled = (
                    bool(logging_config.get("LoggingEnabled"))
                    if checks["logging"] != "access_denied"
                    else None
                )

                # Governance findings
                if checks["encryption"] == "not_configured":
                    findings.append("Default encryption configuration requires review")

                if any(
                    encryption_type not in S3_APPROVED_ENCRYPTION_TYPES
                    for encryption_type in encryption_types
                ):
                    findings.append("Encryption type is outside project policy")

                if S3_REQUIRE_PUBLIC_ACCESS_BLOCK and public_access_blocked is False:
                    findings.append("Bucket-level public access block is incomplete")

                if policy_public is True:
                    findings.append("Bucket policy is classified as public")

                if (
                    S3_REQUIRE_VERSIONING
                    and versioning_status is not None
                    and versioning_status != "Enabled"
                ):
                    findings.append("Bucket versioning is not enabled")

                if (
                    S3_REQUIRE_LIFECYCLE
                    and checks["lifecycle"] != "access_denied"
                    and not enabled_lifecycle_rules
                ):
                    findings.append(
                        "No enabled lifecycle rules - review storage governance"
                    )

                if S3_REQUIRE_ACCESS_LOGGING and logging_enabled is False:
                    findings.append("Server access logging is not enabled")

                if compliance["compliant"] is False:
                    findings.append("Missing required tags")

                for check, status in checks.items():
                    if status == "access_denied":
                        findings.append(f"Unable to evaluate {check} - access denied")

                creation_date = bucket.get("CreationDate")

                resource = {
                    "resource_type": "S3",
                    "resource_id": bucket_name,
                    "name": tags.get("Name", bucket_name),
                    "region": bucket_region,
                    "state": "available",
                    "creation_date": (
                        creation_date.isoformat() if creation_date else None
                    ),
                    "encryption_types": encryption_types,
                    "public_access_blocked": public_access_blocked,
                    "public_policy": policy_public,
                    "versioning": versioning_status,
                    "lifecycle_rule_count": (
                        len(lifecycle_rules)
                        if checks["lifecycle"] != "access_denied"
                        else None
                    ),
                    "enabled_lifecycle_rule_count": (
                        len(enabled_lifecycle_rules)
                        if checks["lifecycle"] != "access_denied"
                        else None
                    ),
                    "logging_enabled": logging_enabled,
                    "environment": tags.get("Environment", ""),
                    "owner": tags.get("Owner", ""),
                    "cost_center": tags.get("CostCenter", ""),
                    "tag_compliant": compliance["compliant"],
                    "missing_tags": compliance["missing_tags"],
                    "configuration_checks": checks,
                    "findings": findings,
                    "tags": tags,
                }

                inventory.append(resource)

        logger.info(
            "Collected %s S3 buckets across the account",
            len(inventory),
        )

    except (ClientError, BotoCoreError):
        logger.exception("Failed to collect S3 inventory")
        raise

    return inventory
