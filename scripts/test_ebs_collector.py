"""Offline tests for EBS inventory, governance and illustrative storage pricing."""

import unittest
from datetime import UTC, datetime
from unittest.mock import Mock, patch

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError
from botocore.stub import Stubber

from src.collectors.ebs import collect_ebs_volumes
from src.utils.pricing import estimate_ebs_monthly_cost

REGION = "us-east-1"
VOLUME_ID = "vol-0123456789abcdef0"
OTHER_VOLUME_ID = "vol-0fedcba9876543210"
INSTANCE_ID = "i-0123456789abcdef0"
CREATED = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
TAGS = {
    "Name": "test-volume",
    "Environment": "dev",
    "Owner": "test-owner",
    "CostCenter": "test-cost-center",
}


def volume(volume_id=VOLUME_ID, **overrides):
    """Return fresh synthetic DescribeVolumes metadata."""
    response = {
        "VolumeId": volume_id,
        "AvailabilityZone": f"{REGION}a",
        "VolumeType": "gp3",
        "State": "in-use",
        "Size": 100,
        "Iops": 3000,
        "Throughput": 125,
        "Encrypted": True,
        "KmsKeyId": "arn:aws:kms:us-east-1:123456789012:key/test-key",
        "SnapshotId": "snap-0123456789abcdef0",
        "Attachments": [{"InstanceId": INSTANCE_ID}],
        "CreateTime": CREATED,
        "Tags": [{"Key": k, "Value": v} for k, v in TAGS.items()],
    }
    response.update(overrides)
    return response


class EBSCollectorTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.client = self.session.client.return_value
        self.paginator = self.client.get_paginator.return_value

    def collect_pages(self, *pages, region=REGION):
        self.paginator.paginate.return_value = iter(pages)
        result = collect_ebs_volumes(self.session, region)
        self.session.client.assert_called_once_with("ec2", region_name=region)
        self.client.get_paginator.assert_called_once_with("describe_volumes")
        self.paginator.paginate.assert_called_once_with()
        return result

    def collect_volumes(self, *volumes, region=REGION):
        return self.collect_pages({"Volumes": list(volumes)}, region=region)

    def test_attached_encrypted_gp3_complete_resource_schema(self):
        self.assertEqual(
            self.collect_volumes(volume()),
            [
                {
                    "resource_type": "EBS",
                    "resource_id": VOLUME_ID,
                    "name": "test-volume",
                    "region": REGION,
                    "availability_zone": f"{REGION}a",
                    "volume_type": "gp3",
                    "state": "in-use",
                    "size_gb": 100,
                    "iops": 3000,
                    "throughput": 125,
                    "encrypted": True,
                    "kms_key_id": "arn:aws:kms:us-east-1:123456789012:key/test-key",
                    "snapshot_id": "snap-0123456789abcdef0",
                    "attached_instances": [INSTANCE_ID],
                    "attachment_count": 1,
                    "create_time": CREATED.isoformat(),
                    "estimated_monthly_storage_cost_usd": 8.0,
                    "environment": "dev",
                    "owner": "test-owner",
                    "cost_center": "test-cost-center",
                    "tag_compliant": True,
                    "missing_tags": [],
                    "findings": [],
                    "tags": TAGS,
                }
            ],
        )

    def test_available_unattached_volume_has_review_finding(self):
        resource = self.collect_volumes(volume(State="available", Attachments=[]))[0]
        self.assertEqual(resource["attached_instances"], [])
        self.assertEqual(resource["attachment_count"], 0)
        self.assertEqual(
            resource["findings"], ["Unattached EBS volume - review necessity"]
        )

    def test_available_volume_with_attachment_has_no_unattached_finding(self):
        # Defensive check of the current predicate for transitional metadata.
        resource = self.collect_volumes(volume(State="available"))[0]
        self.assertEqual(resource["attachment_count"], 1)
        self.assertEqual(resource["findings"], [])

    def test_in_use_volume_without_attachments_has_no_unattached_finding(self):
        resource = self.collect_volumes(volume(Attachments=[]))[0]
        self.assertEqual(resource["attachment_count"], 0)
        self.assertEqual(resource["findings"], [])

    def test_unencrypted_volume_has_security_finding(self):
        resource = self.collect_volumes(volume(Encrypted=False))[0]
        self.assertFalse(resource["encrypted"])
        self.assertEqual(resource["findings"], ["EBS volume is not encrypted"])

    def test_gp2_volume_has_migration_finding_and_monthly_cost(self):
        resource = self.collect_volumes(volume(VolumeType="gp2", Size=120))[0]
        self.assertEqual(resource["estimated_monthly_storage_cost_usd"], 12.0)
        self.assertEqual(resource["findings"], ["Review migration from gp2 to gp3"])

    def test_all_four_findings_can_coexist(self):
        resource = self.collect_volumes(
            volume(
                State="available",
                Attachments=[],
                Encrypted=False,
                VolumeType="gp2",
                Tags=[],
            )
        )[0]
        self.assertEqual(
            resource["findings"],
            [
                "Unattached EBS volume - review necessity",
                "EBS volume is not encrypted",
                "Review migration from gp2 to gp3",
                "Missing required tags",
            ],
        )
        self.assertFalse(resource["tag_compliant"])
        self.assertEqual(resource["missing_tags"], list(TAGS))

    def test_blank_and_missing_tags(self):
        resource = self.collect_volumes(
            volume(
                Tags=[{"Key": "Name", "Value": "disk"}, {"Key": "Owner", "Value": " "}]
            )
        )[0]
        self.assertEqual(resource["name"], "disk")
        self.assertFalse(resource["tag_compliant"])
        self.assertEqual(
            resource["missing_tags"], ["Environment", "Owner", "CostCenter"]
        )
        self.assertEqual(resource["findings"], ["Missing required tags"])

    def test_attachment_count_preserves_entries_without_instance_ids(self):
        other_instance = "i-0fedcba9876543210"
        resource = self.collect_volumes(
            volume(
                Attachments=[
                    {"InstanceId": INSTANCE_ID},
                    {},
                    {"InstanceId": ""},
                    {"InstanceId": other_instance},
                ]
            )
        )[0]
        self.assertEqual(resource["attachment_count"], 4)
        self.assertEqual(resource["attached_instances"], [INSTANCE_ID, other_instance])

    def test_sparse_volume_uses_existing_defaults(self):
        resource = self.collect_volumes({"VolumeId": VOLUME_ID})[0]
        self.assertEqual(resource["name"], "Unnamed")
        self.assertEqual(resource["state"], "unknown")
        self.assertEqual(resource["volume_type"], "unknown")
        self.assertEqual(resource["size_gb"], 0)
        self.assertFalse(resource["encrypted"])
        self.assertEqual(resource["attachment_count"], 0)
        self.assertEqual(resource["attached_instances"], [])
        self.assertEqual(resource["tags"], {})
        self.assertEqual(resource["missing_tags"], list(TAGS))
        self.assertEqual(
            resource["findings"],
            ["EBS volume is not encrypted", "Missing required tags"],
        )
        for field in (
            "availability_zone",
            "iops",
            "throughput",
            "kms_key_id",
            "snapshot_id",
            "create_time",
            "estimated_monthly_storage_cost_usd",
        ):
            with self.subTest(field=field):
                self.assertIsNone(resource[field])

    def test_unpriced_region_is_not_reported_as_zero_cost(self):
        resource = self.collect_volumes(
            volume(AvailabilityZone="us-west-2a"), region="us-west-2"
        )[0]
        self.assertEqual(resource["region"], "us-west-2")
        self.assertIsNone(resource["estimated_monthly_storage_cost_usd"])

    def test_unpriced_volume_type_is_not_reported_as_zero_cost(self):
        resource = self.collect_volumes(volume(VolumeType="future-type"))[0]
        self.assertIsNone(resource["estimated_monthly_storage_cost_usd"])

    def test_multiple_volumes_in_one_page(self):
        resources = self.collect_volumes(volume(), volume(OTHER_VOLUME_ID, Size=200))
        self.assertEqual(
            [r["resource_id"] for r in resources], [VOLUME_ID, OTHER_VOLUME_ID]
        )
        self.assertEqual(
            [r["estimated_monthly_storage_cost_usd"] for r in resources], [8.0, 16.0]
        )

    def test_multiple_mock_pages(self):
        resources = self.collect_pages(
            {"Volumes": [volume()]}, {}, {"Volumes": [volume(OTHER_VOLUME_ID)]}
        )
        self.assertEqual(
            [r["resource_id"] for r in resources], [VOLUME_ID, OTHER_VOLUME_ID]
        )

    def test_empty_pages(self):
        self.assertEqual(self.collect_pages({}, {"Volumes": []}), [])

    def test_no_pages(self):
        self.assertEqual(self.collect_pages(), [])

    def test_access_denied_is_logged_and_propagated(self):
        error = ClientError(
            {"Error": {"Code": "UnauthorizedOperation", "Message": "Synthetic denial"}},
            "DescribeVolumes",
        )
        self.paginator.paginate.side_effect = error
        with (
            self.assertLogs("src.collectors.ebs", level="ERROR") as logs,
            self.assertRaises(ClientError) as caught,
        ):
            collect_ebs_volumes(self.session, REGION)
        self.assertIs(caught.exception, error)
        self.assertIn("Failed to collect EBS inventory", logs.output[0])

    def test_throttling_after_first_page_propagates_without_partial_return(self):
        error = ClientError(
            {
                "Error": {
                    "Code": "RequestLimitExceeded",
                    "Message": "Synthetic throttle",
                }
            },
            "DescribeVolumes",
        )

        def pages():
            yield {"Volumes": [volume()]}
            raise error

        self.paginator.paginate.return_value = pages()
        with (
            self.assertLogs("src.collectors.ebs", level="ERROR"),
            self.assertRaises(ClientError) as caught,
        ):
            collect_ebs_volumes(self.session, REGION)
        self.assertIs(caught.exception, error)

    def test_endpoint_failure_is_logged_and_propagated(self):
        error = EndpointConnectionError(
            endpoint_url="https://ec2.us-east-1.amazonaws.com"
        )
        self.paginator.paginate.side_effect = error
        with (
            self.assertLogs("src.collectors.ebs", level="ERROR"),
            self.assertRaises(EndpointConnectionError) as caught,
        ):
            collect_ebs_volumes(self.session, REGION)
        self.assertIs(caught.exception, error)

    def test_real_boto3_paginator_follows_next_token_offline(self):
        client = boto3.session.Session(
            aws_access_key_id="testing",
            aws_secret_access_key="testing",
            aws_session_token="testing",
            region_name=REGION,
        ).client("ec2", endpoint_url="https://ec2.us-east-1.amazonaws.com")
        self.addCleanup(client.close)
        self.session.client.return_value = client
        with (
            patch.object(
                client._endpoint.http_session,
                "send",
                side_effect=AssertionError("Unexpected network request"),
            ) as send,
            Stubber(client) as stubber,
        ):
            stubber.add_response(
                "describe_volumes", {"Volumes": [volume()], "NextToken": "page-2"}, {}
            )
            stubber.add_response(
                "describe_volumes",
                {"Volumes": [volume(OTHER_VOLUME_ID)]},
                {"NextToken": "page-2"},
            )
            resources = collect_ebs_volumes(self.session, REGION)
            stubber.assert_no_pending_responses()
            send.assert_not_called()
        self.session.client.assert_called_once_with("ec2", region_name=REGION)
        self.assertEqual(
            [r["resource_id"] for r in resources], [VOLUME_ID, OTHER_VOLUME_ID]
        )


class EBSPricingTests(unittest.TestCase):
    def test_all_configured_storage_rates(self):
        # Fixed expected values document the project's illustrative assumptions.
        for volume_type, expected in {
            "gp3": 8.0,
            "gp2": 10.0,
            "io1": 12.5,
            "io2": 12.5,
            "st1": 4.5,
            "sc1": 1.5,
            "standard": 5.0,
        }.items():
            with self.subTest(volume_type=volume_type):
                self.assertEqual(
                    estimate_ebs_monthly_cost(volume_type, 100, REGION), expected
                )

    def test_unpriced_region_returns_none(self):
        self.assertIsNone(estimate_ebs_monthly_cost("gp3", 100, "us-west-2"))

    def test_unpriced_volume_type_returns_none(self):
        self.assertIsNone(estimate_ebs_monthly_cost("future-type", 100, REGION))

    def test_zero_capacity_in_priced_region_returns_zero(self):
        self.assertEqual(estimate_ebs_monthly_cost("gp3", 0, REGION), 0.0)

    def test_rounds_monthly_cost_to_cents(self):
        self.assertEqual(estimate_ebs_monthly_cost("io1", 3, REGION), 0.38)


if __name__ == "__main__":
    unittest.main()
