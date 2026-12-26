"""Offline S3 inventory, governance and configuration-status tests."""

import unittest
from datetime import UTC, datetime
from unittest.mock import Mock, call, patch

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError
from botocore.stub import Stubber

from src.collectors.s3 import collect_s3_buckets, get_bucket_configuration

REGION = "us-east-1"
BUCKET = "blackarrow-test-bucket"
CREATED = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
TAGS = {
    "Name": "test-s3",
    "Environment": "dev",
    "Owner": "test-owner",
    "CostCenter": "test-cost-center",
}
PUBLIC_KEYS = (
    "BlockPublicAcls",
    "IgnorePublicAcls",
    "BlockPublicPolicy",
    "RestrictPublicBuckets",
)
CHECK_OPERATIONS = {
    "location": "get_bucket_location",
    "tags": "get_bucket_tagging",
    "encryption": "get_bucket_encryption",
    "public_access_block": "get_public_access_block",
    "policy": "get_bucket_policy_status",
    "versioning": "get_bucket_versioning",
    "lifecycle": "get_bucket_lifecycle_configuration",
    "logging": "get_bucket_logging",
}


def aws_error(code, operation):
    return ClientError(
        {"Error": {"Code": code, "Message": "Synthetic error"}}, operation
    )


def bucket(name=BUCKET):
    return {"Name": name, "CreationDate": CREATED}


def configurations():
    """Return fresh, synthetic compliant configuration responses."""
    return {
        "get_bucket_location": {"LocationConstraint": None},
        "get_bucket_tagging": {
            "TagSet": [{"Key": key, "Value": value} for key, value in TAGS.items()]
        },
        "get_bucket_encryption": {
            "ServerSideEncryptionConfiguration": {
                "Rules": [
                    {"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": "AES256"}}
                ]
            }
        },
        "get_public_access_block": {
            "PublicAccessBlockConfiguration": dict.fromkeys(PUBLIC_KEYS, True)
        },
        "get_bucket_policy_status": {"PolicyStatus": {"IsPublic": False}},
        "get_bucket_versioning": {"Status": "Enabled"},
        "get_bucket_lifecycle_configuration": {
            "Rules": [
                {
                    "ID": "expire",
                    "Status": "Enabled",
                    "Filter": {"Prefix": ""},
                    "Expiration": {"Days": 90},
                }
            ]
        },
        "get_bucket_logging": {
            "LoggingEnabled": {
                "TargetBucket": "test-log-bucket",
                "TargetPrefix": "logs/",
            }
        },
    }


class S3ConfigurationTests(unittest.TestCase):
    def test_available_response_and_exact_bucket_parameter(self):
        client = Mock()
        client.get_bucket_versioning.return_value = {"Status": "Enabled"}
        self.assertEqual(
            get_bucket_configuration(client, "get_bucket_versioning", BUCKET),
            ({"Status": "Enabled"}, "available"),
        )
        client.get_bucket_versioning.assert_called_once_with(Bucket=BUCKET)

    def test_missing_code_is_classified_only_when_expected(self):
        client = Mock()
        client.get_bucket_tagging.side_effect = aws_error(
            "NoSuchTagSet", "GetBucketTagging"
        )
        self.assertEqual(
            get_bucket_configuration(
                client, "get_bucket_tagging", BUCKET, ("NoSuchTagSet",)
            ),
            ({}, "not_configured"),
        )
        with self.assertRaises(ClientError):
            get_bucket_configuration(client, "get_bucket_tagging", BUCKET)

    def test_all_access_denied_codes_are_logged_and_classified(self):
        for code in ("AccessDenied", "403", "AllAccessDisabled"):
            with self.subTest(code=code):
                client = Mock()
                client.get_bucket_versioning.side_effect = aws_error(
                    code, "GetBucketVersioning"
                )
                with self.assertLogs("src.collectors.s3", level="WARNING") as logs:
                    result = get_bucket_configuration(
                        client, "get_bucket_versioning", BUCKET
                    )
                self.assertEqual(result, ({}, "access_denied"))
                self.assertIn(
                    f"Access denied: get_bucket_versioning on {BUCKET}", logs.output[0]
                )

    def test_unexpected_client_error_propagates(self):
        client = Mock()
        error = aws_error("SlowDown", "GetBucketVersioning")
        client.get_bucket_versioning.side_effect = error
        with self.assertRaises(ClientError) as caught:
            get_bucket_configuration(client, "get_bucket_versioning", BUCKET)
        self.assertIs(caught.exception, error)

    def test_endpoint_error_propagates(self):
        client = Mock()
        error = EndpointConnectionError(endpoint_url="https://s3.example.invalid")
        client.get_bucket_versioning.side_effect = error
        with self.assertRaises(EndpointConnectionError) as caught:
            get_bucket_configuration(client, "get_bucket_versioning", BUCKET)
        self.assertIs(caught.exception, error)


class S3CollectorTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.discovery = Mock()
        self.regional = Mock()
        self.session.client.side_effect = lambda service, region_name: (
            self.discovery if region_name == REGION else self.regional
        )
        self.paginator = self.discovery.get_paginator.return_value
        self.paginator.paginate.return_value = iter([{"Buckets": [bucket()]}])
        for client in (self.discovery, self.regional):
            for operation, response in configurations().items():
                getattr(client, operation).return_value = response

    def collect_one(self):
        result = collect_s3_buckets(self.session, REGION)
        self.assertEqual(len(result), 1)
        self.discovery.get_paginator.assert_called_once_with("list_buckets")
        self.paginator.paginate.assert_called_once_with()
        return result[0]

    def test_compliant_bucket_complete_resource_schema(self):
        result = self.collect_one()
        self.assertEqual(
            result,
            {
                "resource_type": "S3",
                "resource_id": BUCKET,
                "name": TAGS["Name"],
                "region": REGION,
                "state": "available",
                "creation_date": CREATED.isoformat(),
                "encryption_types": ["AES256"],
                "public_access_blocked": True,
                "public_policy": False,
                "versioning": "Enabled",
                "lifecycle_rule_count": 1,
                "enabled_lifecycle_rule_count": 1,
                "logging_enabled": True,
                "environment": TAGS["Environment"],
                "owner": TAGS["Owner"],
                "cost_center": TAGS["CostCenter"],
                "tag_compliant": True,
                "missing_tags": [],
                "configuration_checks": dict.fromkeys(CHECK_OPERATIONS, "available"),
                "findings": [],
                "tags": TAGS,
            },
        )
        self.assertEqual(
            self.session.client.call_args_list, [call("s3", region_name=REGION)] * 2
        )
        for operation in CHECK_OPERATIONS.values():
            getattr(self.discovery, operation).assert_called_once_with(Bucket=BUCKET)

    def test_explicit_bucket_region_uses_regional_client(self):
        self.discovery.get_bucket_location.return_value = {
            "LocationConstraint": "us-west-2"
        }
        result = self.collect_one()
        self.assertEqual(result["region"], "us-west-2")
        self.session.client.assert_has_calls(
            [call("s3", region_name=REGION), call("s3", region_name="us-west-2")]
        )
        for operation in list(CHECK_OPERATIONS.values())[1:]:
            getattr(self.regional, operation).assert_called_once_with(Bucket=BUCKET)
            getattr(self.discovery, operation).assert_not_called()

    def test_legacy_eu_region_is_normalized(self):
        self.discovery.get_bucket_location.return_value = {"LocationConstraint": "EU"}
        self.assertEqual(self.collect_one()["region"], "eu-west-1")
        self.session.client.assert_called_with("s3", region_name="eu-west-1")

    def test_missing_location_constraint_defaults_to_us_east_1(self):
        self.discovery.get_bucket_location.return_value = {}
        self.assertEqual(self.collect_one()["region"], REGION)

    def test_location_denied_uses_discovery_client_and_unknown_region(self):
        self.discovery.get_bucket_location.side_effect = aws_error(
            "AccessDenied", "GetBucketLocation"
        )
        result = self.collect_one()
        self.assertIsNone(result["region"])
        self.assertEqual(result["configuration_checks"]["location"], "access_denied")
        self.assertEqual(
            result["findings"], ["Unable to evaluate location - access denied"]
        )
        self.session.client.assert_called_once_with("s3", region_name=REGION)
        self.discovery.get_bucket_tagging.assert_called_once_with(Bucket=BUCKET)

    def test_missing_tag_set_is_noncompliant(self):
        self.discovery.get_bucket_tagging.side_effect = aws_error(
            "NoSuchTagSet", "GetBucketTagging"
        )
        result = self.collect_one()
        self.assertEqual(result["configuration_checks"]["tags"], "not_configured")
        self.assertFalse(result["tag_compliant"])
        self.assertEqual(result["missing_tags"], list(TAGS))
        self.assertEqual(result["name"], BUCKET)
        self.assertEqual(result["findings"], ["Missing required tags"])

    def test_blank_and_missing_tags(self):
        self.discovery.get_bucket_tagging.return_value = {
            "TagSet": [
                {"Key": "Name", "Value": " "},
                {"Key": "Environment", "Value": "dev"},
            ]
        }
        result = self.collect_one()
        self.assertFalse(result["tag_compliant"])
        self.assertEqual(result["missing_tags"], ["Name", "Owner", "CostCenter"])
        self.assertEqual(result["owner"], "")

    def test_approved_encryption_algorithms(self):
        algorithms = ["AES256", "aws:kms", "aws:kms:dsse"]
        self.discovery.get_bucket_encryption.return_value = {
            "ServerSideEncryptionConfiguration": {
                "Rules": [
                    {"ApplyServerSideEncryptionByDefault": {"SSEAlgorithm": algorithm}}
                    for algorithm in algorithms
                ]
            }
        }
        result = self.collect_one()
        self.assertEqual(result["encryption_types"], algorithms)
        self.assertEqual(result["findings"], [])

    def test_unapproved_encryption_algorithm(self):
        self.discovery.get_bucket_encryption.return_value = {
            "ServerSideEncryptionConfiguration": {
                "Rules": [
                    {
                        "ApplyServerSideEncryptionByDefault": {
                            "SSEAlgorithm": "unapproved"
                        }
                    }
                ]
            }
        }
        result = self.collect_one()
        self.assertEqual(
            result["findings"], ["Encryption type is outside project policy"]
        )

    def test_missing_encryption_configuration_requires_review(self):
        self.discovery.get_bucket_encryption.side_effect = aws_error(
            "ServerSideEncryptionConfigurationNotFoundError", "GetBucketEncryption"
        )
        result = self.collect_one()
        self.assertEqual(result["encryption_types"], [])
        self.assertEqual(result["configuration_checks"]["encryption"], "not_configured")
        self.assertEqual(
            result["findings"], ["Default encryption configuration requires review"]
        )

    def test_incomplete_public_access_block(self):
        config = dict.fromkeys(PUBLIC_KEYS, True)
        config["RestrictPublicBuckets"] = False
        self.discovery.get_public_access_block.return_value = {
            "PublicAccessBlockConfiguration": config
        }
        result = self.collect_one()
        self.assertFalse(result["public_access_blocked"])
        self.assertEqual(
            result["findings"], ["Bucket-level public access block is incomplete"]
        )

    def test_missing_public_access_block(self):
        self.discovery.get_public_access_block.side_effect = aws_error(
            "NoSuchPublicAccessBlockConfiguration", "GetPublicAccessBlock"
        )
        result = self.collect_one()
        self.assertFalse(result["public_access_blocked"])
        self.assertEqual(
            result["configuration_checks"]["public_access_block"], "not_configured"
        )
        self.assertEqual(
            result["findings"], ["Bucket-level public access block is incomplete"]
        )

    def test_public_bucket_policy(self):
        self.discovery.get_bucket_policy_status.return_value = {
            "PolicyStatus": {"IsPublic": True}
        }
        result = self.collect_one()
        self.assertTrue(result["public_policy"])
        self.assertEqual(result["findings"], ["Bucket policy is classified as public"])

    def test_missing_bucket_policy(self):
        self.discovery.get_bucket_policy_status.side_effect = aws_error(
            "NoSuchBucketPolicy", "GetBucketPolicyStatus"
        )
        result = self.collect_one()
        self.assertFalse(result["public_policy"])
        self.assertEqual(result["configuration_checks"]["policy"], "not_configured")
        self.assertEqual(result["findings"], [])

    def test_versioning_suspended(self):
        self.discovery.get_bucket_versioning.return_value = {"Status": "Suspended"}
        result = self.collect_one()
        self.assertEqual(result["versioning"], "Suspended")
        self.assertEqual(result["findings"], ["Bucket versioning is not enabled"])

    def test_versioning_unconfigured_defaults_to_disabled(self):
        self.discovery.get_bucket_versioning.return_value = {}
        result = self.collect_one()
        self.assertEqual(result["versioning"], "Disabled")
        self.assertEqual(result["findings"], ["Bucket versioning is not enabled"])

    def test_lifecycle_counts_enabled_and_disabled_rules(self):
        self.discovery.get_bucket_lifecycle_configuration.return_value = {
            "Rules": [{"Status": "Enabled"}, {"Status": "Disabled"}]
        }
        result = self.collect_one()
        self.assertEqual(result["lifecycle_rule_count"], 2)
        self.assertEqual(result["enabled_lifecycle_rule_count"], 1)
        self.assertEqual(result["findings"], [])

    def test_disabled_lifecycle_rules_do_not_satisfy_policy(self):
        self.discovery.get_bucket_lifecycle_configuration.return_value = {
            "Rules": [{"Status": "Disabled"}]
        }
        result = self.collect_one()
        self.assertEqual(result["lifecycle_rule_count"], 1)
        self.assertEqual(result["enabled_lifecycle_rule_count"], 0)
        self.assertEqual(
            result["findings"],
            ["No enabled lifecycle rules - review storage governance"],
        )

    def test_missing_lifecycle_configuration(self):
        self.discovery.get_bucket_lifecycle_configuration.side_effect = aws_error(
            "NoSuchLifecycleConfiguration", "GetBucketLifecycleConfiguration"
        )
        result = self.collect_one()
        self.assertEqual(result["lifecycle_rule_count"], 0)
        self.assertEqual(result["configuration_checks"]["lifecycle"], "not_configured")
        self.assertEqual(
            result["findings"],
            ["No enabled lifecycle rules - review storage governance"],
        )

    def test_logging_disabled(self):
        self.discovery.get_bucket_logging.return_value = {}
        result = self.collect_one()
        self.assertFalse(result["logging_enabled"])
        self.assertEqual(result["findings"], ["Server access logging is not enabled"])

    def test_all_configuration_access_denied_remains_unknown(self):
        for operation in CHECK_OPERATIONS.values():
            getattr(self.discovery, operation).side_effect = aws_error(
                "AccessDenied", operation
            )
        with self.assertLogs("src.collectors.s3", level="WARNING"):
            result = self.collect_one()
        self.assertEqual(
            result["configuration_checks"],
            dict.fromkeys(CHECK_OPERATIONS, "access_denied"),
        )
        for key in (
            "region",
            "public_access_blocked",
            "public_policy",
            "versioning",
            "lifecycle_rule_count",
            "enabled_lifecycle_rule_count",
            "logging_enabled",
            "tag_compliant",
        ):
            self.assertIsNone(result[key], key)
        self.assertEqual(result["encryption_types"], [])
        self.assertEqual(result["missing_tags"], [])
        self.assertEqual(
            result["findings"],
            [f"Unable to evaluate {key} - access denied" for key in CHECK_OPERATIONS],
        )

    def test_partial_access_denial_retains_other_governance_findings(self):
        self.discovery.get_bucket_encryption.side_effect = aws_error(
            "403", "GetBucketEncryption"
        )
        self.discovery.get_bucket_versioning.return_value = {"Status": "Suspended"}
        result = self.collect_one()
        self.assertEqual(
            result["findings"],
            [
                "Bucket versioning is not enabled",
                "Unable to evaluate encryption - access denied",
            ],
        )
        self.assertTrue(result["tag_compliant"])

    def test_optional_requirements_can_be_disabled(self):
        self.discovery.get_public_access_block.return_value = {}
        self.discovery.get_bucket_versioning.return_value = {}
        self.discovery.get_bucket_lifecycle_configuration.return_value = {}
        self.discovery.get_bucket_logging.return_value = {}
        with patch.multiple(
            "src.collectors.s3",
            S3_REQUIRE_PUBLIC_ACCESS_BLOCK=False,
            S3_REQUIRE_VERSIONING=False,
            S3_REQUIRE_LIFECYCLE=False,
            S3_REQUIRE_ACCESS_LOGGING=False,
        ):
            result = self.collect_one()
        self.assertEqual(result["findings"], [])
        self.assertFalse(result["public_access_blocked"])
        self.assertEqual(result["versioning"], "Disabled")
        self.assertEqual(result["enabled_lifecycle_rule_count"], 0)
        self.assertFalse(result["logging_enabled"])

    def test_missing_creation_date(self):
        self.paginator.paginate.return_value = iter([{"Buckets": [{"Name": BUCKET}]}])
        self.assertIsNone(self.collect_one()["creation_date"])

    def test_multiple_buckets_and_pages(self):
        self.paginator.paginate.return_value = iter(
            [
                {"Buckets": [bucket("test-a"), bucket("test-b")]},
                {},
                {"Buckets": [bucket("test-c")]},
            ]
        )
        result = collect_s3_buckets(self.session, REGION)
        self.assertEqual(
            [item["resource_id"] for item in result], ["test-a", "test-b", "test-c"]
        )
        self.assertEqual(
            self.discovery.get_bucket_location.call_args_list,
            [call(Bucket=name) for name in ("test-a", "test-b", "test-c")],
        )

    def test_empty_pages(self):
        self.paginator.paginate.return_value = iter([{}, {"Buckets": []}])
        self.assertEqual(collect_s3_buckets(self.session, REGION), [])
        self.discovery.get_bucket_location.assert_not_called()

    def test_no_pages(self):
        self.paginator.paginate.return_value = iter([])
        self.assertEqual(collect_s3_buckets(self.session, REGION), [])

    def test_list_access_denied_propagates(self):
        error = aws_error("AccessDenied", "ListBuckets")
        self.paginator.paginate.side_effect = error
        with (
            self.assertLogs("src.collectors.s3", level="ERROR"),
            self.assertRaises(ClientError) as caught,
        ):
            collect_s3_buckets(self.session, REGION)
        self.assertIs(caught.exception, error)

    def test_throttling_after_first_page_propagates(self):
        error = aws_error("SlowDown", "ListBuckets")

        def pages():
            yield {"Buckets": [bucket()]}
            raise error

        self.paginator.paginate.return_value = pages()
        with (
            self.assertLogs("src.collectors.s3", level="ERROR"),
            self.assertRaises(ClientError) as caught,
        ):
            collect_s3_buckets(self.session, REGION)
        self.assertIs(caught.exception, error)
        self.discovery.get_bucket_logging.assert_called_once_with(Bucket=BUCKET)

    def test_configuration_throttling_propagates(self):
        error = aws_error("SlowDown", "GetBucketEncryption")
        self.discovery.get_bucket_encryption.side_effect = error
        with (
            self.assertLogs("src.collectors.s3", level="ERROR"),
            self.assertRaises(ClientError) as caught,
        ):
            collect_s3_buckets(self.session, REGION)
        self.assertIs(caught.exception, error)
        self.discovery.get_public_access_block.assert_not_called()

    def test_configuration_endpoint_failure_propagates(self):
        error = EndpointConnectionError(endpoint_url="https://s3.example.invalid")
        self.discovery.get_bucket_logging.side_effect = error
        with (
            self.assertLogs("src.collectors.s3", level="ERROR"),
            self.assertRaises(EndpointConnectionError) as caught,
        ):
            collect_s3_buckets(self.session, REGION)
        self.assertIs(caught.exception, error)

    def test_real_boto3_paginator_and_configuration_calls_offline(self):
        client = boto3.session.Session(
            aws_access_key_id="testing",
            aws_secret_access_key="testing",
            aws_session_token="testing",
            region_name=REGION,
        ).client("s3")
        session = Mock()
        session.client.return_value = client
        self.addCleanup(client.close)
        with (
            Stubber(client) as stubber,
            patch.object(
                client._endpoint.http_session,
                "send",
                side_effect=AssertionError("Live AWS requests are forbidden"),
            ) as network,
        ):
            for index, name in enumerate(("test-first-bucket", "test-second-bucket")):
                response = {"Buckets": [bucket(name)]}
                if index == 0:
                    response["ContinuationToken"] = "test-next-token"
                params = {} if index == 0 else {"ContinuationToken": "test-next-token"}
                stubber.add_response("list_buckets", response, params)
                for operation, response in configurations().items():
                    if operation == "get_bucket_location":
                        response = {}
                    stubber.add_response(operation, response, {"Bucket": name})
            result = collect_s3_buckets(session, REGION)
            stubber.assert_no_pending_responses()
            network.assert_not_called()
        self.assertEqual(
            [item["resource_id"] for item in result],
            ["test-first-bucket", "test-second-bucket"],
        )
        self.assertTrue(all(not item["findings"] for item in result))
        self.assertEqual(
            session.client.call_args_list, [call("s3", region_name=REGION)] * 3
        )


if __name__ == "__main__":
    unittest.main()
