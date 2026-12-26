"""Offline tests for the EC2 inventory collector and its tag integration."""

import unittest
from datetime import UTC, datetime
from unittest.mock import Mock, patch

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError
from botocore.stub import Stubber

from src.collectors.ec2 import collect_ec2_instances

REGION = "us-west-2"
INSTANCE_ID = "i-0123456789abcdef0"
OTHER_INSTANCE_ID = "i-0fedcba9876543210"
LAUNCH_TIME = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
REQUIRED_TAGS = {
    "Name": "test-instance",
    "Environment": "dev",
    "Owner": "test-owner",
    "CostCenter": "test-cost-center",
}


def aws_tags(values):
    """Convert a synthetic tag dictionary to the AWS response shape."""
    return [{"Key": key, "Value": value} for key, value in values.items()]


def instance(instance_id=INSTANCE_ID, state="running", tags=None):
    """Build a fresh synthetic EC2 instance response."""
    return {
        "InstanceId": instance_id,
        "InstanceType": "t3.micro",
        "State": {"Name": state},
        "Placement": {"AvailabilityZone": f"{REGION}a"},
        "PrivateIpAddress": "10.0.0.10",
        "PublicIpAddress": "192.0.2.10",
        "VpcId": "vpc-0123456789abcdef0",
        "SubnetId": "subnet-0123456789abcdef0",
        "LaunchTime": LAUNCH_TIME,
        "Tags": aws_tags(REQUIRED_TAGS if tags is None else tags),
    }


class EC2CollectorTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.client = self.session.client.return_value
        self.paginator = self.client.get_paginator.return_value

    def collect_pages(self, *pages):
        self.paginator.paginate.return_value = iter(pages)
        result = collect_ec2_instances(self.session, REGION)
        self.session.client.assert_called_once_with("ec2", region_name=REGION)
        self.client.get_paginator.assert_called_once_with("describe_instances")
        self.paginator.paginate.assert_called_once_with()
        return result

    def collect_instances(self, *instances):
        return self.collect_pages({"Reservations": [{"Instances": list(instances)}]})

    def test_running_instance_complete_resource_schema(self):
        result = self.collect_instances(instance())
        self.assertEqual(
            result,
            [
                {
                    "resource_type": "EC2",
                    "resource_id": INSTANCE_ID,
                    "name": "test-instance",
                    "region": REGION,
                    "availability_zone": f"{REGION}a",
                    "instance_type": "t3.micro",
                    "state": "running",
                    "private_ip": "10.0.0.10",
                    "public_ip": "192.0.2.10",
                    "vpc_id": "vpc-0123456789abcdef0",
                    "subnet_id": "subnet-0123456789abcdef0",
                    "launch_time": LAUNCH_TIME.isoformat(),
                    "environment": "dev",
                    "owner": "test-owner",
                    "cost_center": "test-cost-center",
                    "tag_compliant": True,
                    "missing_tags": [],
                    "findings": [],
                    "tags": REQUIRED_TAGS,
                }
            ],
        )

    def test_stopped_compliant_instance_has_finops_finding(self):
        resource = self.collect_instances(instance(state="stopped"))[0]
        self.assertTrue(resource["tag_compliant"])
        self.assertEqual(resource["state"], "stopped")
        self.assertEqual(resource["findings"], ["Stopped instance - review necessity"])

    def test_stopped_untagged_instance_has_both_findings(self):
        resource = self.collect_instances(instance(state="stopped", tags={}))[0]
        self.assertFalse(resource["tag_compliant"])
        self.assertEqual(resource["missing_tags"], list(REQUIRED_TAGS))
        self.assertEqual(
            resource["findings"],
            ["Stopped instance - review necessity", "Missing required tags"],
        )

    def test_terminated_instance_is_retained_without_stopped_finding(self):
        resource = self.collect_instances(instance(state="terminated"))[0]
        self.assertEqual(resource["state"], "terminated")
        self.assertEqual(resource["findings"], [])

    def test_multiple_reservations_and_instances(self):
        result = self.collect_pages(
            {
                "Reservations": [
                    {"Instances": [instance(), instance(OTHER_INSTANCE_ID)]},
                    {"Instances": [instance("i-00000000000000001")]},
                ]
            }
        )
        self.assertEqual(
            [resource["resource_id"] for resource in result],
            [INSTANCE_ID, OTHER_INSTANCE_ID, "i-00000000000000001"],
        )

    def test_multiple_mock_pages(self):
        result = self.collect_pages(
            {"Reservations": [{"Instances": [instance()]}]},
            {"Reservations": [{"Instances": [instance(OTHER_INSTANCE_ID)]}]},
        )
        self.assertEqual(
            [resource["resource_id"] for resource in result],
            [INSTANCE_ID, OTHER_INSTANCE_ID],
        )

    def test_empty_pages_and_reservations(self):
        self.assertEqual(
            self.collect_pages(
                {}, {"Reservations": []}, {"Reservations": [{}, {"Instances": []}]}
            ),
            [],
        )

    def test_no_pages(self):
        self.assertEqual(self.collect_pages(), [])

    def test_missing_required_tags(self):
        resource = self.collect_instances(instance(tags={"Name": "test-instance"}))[0]
        self.assertFalse(resource["tag_compliant"])
        self.assertEqual(
            resource["missing_tags"], ["Environment", "Owner", "CostCenter"]
        )
        self.assertEqual(resource["findings"], ["Missing required tags"])
        self.assertEqual(resource["environment"], "")
        self.assertEqual(resource["owner"], "")
        self.assertEqual(resource["cost_center"], "")

    def test_blank_and_whitespace_tags_are_noncompliant(self):
        tags = {**REQUIRED_TAGS, "Owner": "", "CostCenter": "  "}
        resource = self.collect_instances(instance(tags=tags))[0]
        self.assertFalse(resource["tag_compliant"])
        self.assertEqual(resource["missing_tags"], ["Owner", "CostCenter"])
        self.assertEqual(resource["findings"], ["Missing required tags"])
        self.assertEqual(resource["tags"], tags)

    def test_tag_with_missing_value_defaults_to_empty_string(self):
        response = instance()
        response["Tags"] = [
            {"Key": "Name", "Value": "test-instance"},
            {"Key": "Owner"},
        ]
        resource = self.collect_instances(response)[0]
        self.assertEqual(resource["tags"]["Owner"], "")
        self.assertIn("Owner", resource["missing_tags"])
        self.assertFalse(resource["tag_compliant"])

    def test_sparse_metadata_uses_existing_defaults(self):
        resource = self.collect_instances({"InstanceId": INSTANCE_ID})[0]
        self.assertEqual(resource["name"], "Unnamed")
        self.assertEqual(resource["state"], "unknown")
        self.assertEqual(resource["tags"], {})
        self.assertEqual(resource["missing_tags"], list(REQUIRED_TAGS))
        for field in (
            "availability_zone",
            "instance_type",
            "private_ip",
            "public_ip",
            "vpc_id",
            "subnet_id",
            "launch_time",
        ):
            with self.subTest(field=field):
                self.assertIsNone(resource[field])

    def test_access_denied_is_logged_and_propagated(self):
        error = ClientError(
            {"Error": {"Code": "UnauthorizedOperation", "Message": "Synthetic denial"}},
            "DescribeInstances",
        )
        self.paginator.paginate.side_effect = error
        with (
            self.assertLogs("src.collectors.ec2", level="ERROR") as logs,
            self.assertRaises(ClientError) as caught,
        ):
            collect_ec2_instances(self.session, REGION)
        self.assertIs(caught.exception, error)
        self.assertIn("Failed to collect EC2 inventory", logs.output[0])

    def test_throttling_during_pagination_does_not_return_partial_inventory(self):
        error = ClientError(
            {
                "Error": {
                    "Code": "RequestLimitExceeded",
                    "Message": "Synthetic throttle",
                }
            },
            "DescribeInstances",
        )

        def pages():
            yield {"Reservations": [{"Instances": [instance()]}]}
            raise error

        self.paginator.paginate.return_value = pages()
        with (
            self.assertLogs("src.collectors.ec2", level="ERROR"),
            self.assertRaises(ClientError) as caught,
        ):
            collect_ec2_instances(self.session, REGION)
        self.assertIs(caught.exception, error)

    def test_endpoint_failure_is_logged_and_propagated(self):
        error = EndpointConnectionError(
            endpoint_url="https://ec2.us-west-2.amazonaws.com"
        )
        self.paginator.paginate.side_effect = error
        with (
            self.assertLogs("src.collectors.ec2", level="ERROR"),
            self.assertRaises(EndpointConnectionError) as caught,
        ):
            collect_ec2_instances(self.session, REGION)
        self.assertIs(caught.exception, error)

    def test_real_boto3_paginator_follows_next_token_offline(self):
        client = boto3.client(
            "ec2",
            region_name=REGION,
            aws_access_key_id="testing",
            aws_secret_access_key="testing",
            aws_session_token="testing",
        )
        self.addCleanup(client.close)
        self.session.client.return_value = client
        with patch.object(
            client._endpoint.http_session,
            "send",
            side_effect=AssertionError("Unexpected network request"),
        ) as send:
            with Stubber(client) as stubber:
                stubber.add_response(
                    "describe_instances",
                    {
                        "Reservations": [{"Instances": [instance()]}],
                        "NextToken": "page-2",
                    },
                    {},
                )
                stubber.add_response(
                    "describe_instances",
                    {"Reservations": [{"Instances": [instance(OTHER_INSTANCE_ID)]}]},
                    {"NextToken": "page-2"},
                )
                result = collect_ec2_instances(self.session, REGION)
                stubber.assert_no_pending_responses()
            send.assert_not_called()
        self.session.client.assert_called_once_with("ec2", region_name=REGION)
        self.assertEqual(
            [resource["resource_id"] for resource in result],
            [INSTANCE_ID, OTHER_INSTANCE_ID],
        )


if __name__ == "__main__":
    unittest.main()
