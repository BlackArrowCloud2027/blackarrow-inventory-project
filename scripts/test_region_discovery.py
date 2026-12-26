"""Offline tests for AWS region discovery and scan-scope selection."""

import unittest
from unittest.mock import Mock, patch

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError, NoCredentialsError
from botocore.stub import Stubber

from src.utils.regions import (
    discover_enabled_regions,
    filter_regions,
    get_scan_regions,
)

PRIMARY = "us-east-1"
ENABLED = ["us-west-2", "us-east-2", PRIMARY]


def region_response():
    return {
        "Regions": [
            {"RegionName": "us-west-2", "OptInStatus": "opt-in-not-required"},
            {"RegionName": PRIMARY, "OptInStatus": "opt-in-not-required"},
            {"RegionName": "us-east-2", "OptInStatus": "opted-in"},
            {"RegionName": "af-south-1", "OptInStatus": "not-opted-in"},
            {"RegionName": "us-west-2", "OptInStatus": "opt-in-not-required"},
            {"RegionName": "eu-west-1"},
        ]
    }


class RegionDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.client = self.session.client.return_value
        self.client.describe_regions.return_value = region_response()

    def test_enabled_regions_sorted_and_deduplicated(self):
        self.assertEqual(
            discover_enabled_regions(self.session, PRIMARY), sorted(ENABLED)
        )
        self.session.client.assert_called_once_with("ec2", region_name=PRIMARY)
        self.client.describe_regions.assert_called_once_with(AllRegions=True)

    def test_empty_region_responses(self):
        for response in ({}, {"Regions": []}):
            with self.subTest(response=response):
                self.client.describe_regions.return_value = response
                self.assertEqual(discover_enabled_regions(self.session, PRIMARY), [])

    def test_no_enabled_regions(self):
        self.client.describe_regions.return_value = {
            "Regions": [{"RegionName": "af-south-1", "OptInStatus": "not-opted-in"}]
        }
        self.assertEqual(discover_enabled_regions(self.session, PRIMARY), [])

    def test_discovery_access_denied_propagates(self):
        error = ClientError(
            {"Error": {"Code": "UnauthorizedOperation", "Message": "Denied"}},
            "DescribeRegions",
        )
        self.client.describe_regions.side_effect = error
        with (
            self.assertLogs("src.utils.regions", level="ERROR") as logs,
            self.assertRaises(ClientError) as raised,
        ):
            discover_enabled_regions(self.session, PRIMARY)
        self.assertIs(raised.exception, error)
        self.assertIn("AWS region discovery failed", logs.output[0])

    def test_discovery_missing_credentials_propagates(self):
        error = NoCredentialsError()
        self.client.describe_regions.side_effect = error
        with (
            self.assertLogs("src.utils.regions", level="ERROR"),
            self.assertRaises(NoCredentialsError) as raised,
        ):
            discover_enabled_regions(self.session, PRIMARY)
        self.assertIs(raised.exception, error)

    def test_discovery_endpoint_failure_propagates(self):
        error = EndpointConnectionError(endpoint_url="https://ec2.example.invalid")
        self.client.describe_regions.side_effect = error
        with (
            self.assertLogs("src.utils.regions", level="ERROR"),
            self.assertRaises(EndpointConnectionError) as raised,
        ):
            discover_enabled_regions(self.session, PRIMARY)
        self.assertIs(raised.exception, error)

    def test_discovery_throttling_propagates(self):
        error = ClientError(
            {"Error": {"Code": "RequestLimitExceeded", "Message": "Throttled"}},
            "DescribeRegions",
        )
        self.client.describe_regions.side_effect = error
        with (
            self.assertLogs("src.utils.regions", level="ERROR"),
            self.assertRaises(ClientError) as raised,
        ):
            discover_enabled_regions(self.session, PRIMARY)
        self.assertIs(raised.exception, error)

    def test_client_creation_failure_propagates(self):
        error = NoCredentialsError()
        self.session.client.side_effect = error
        with self.assertRaises(NoCredentialsError) as raised:
            discover_enabled_regions(self.session, PRIMARY)
        self.assertIs(raised.exception, error)
        self.client.describe_regions.assert_not_called()

    def test_real_boto3_describe_regions_offline(self):
        # Explicit credentials and a transport guard prevent live AWS calls.
        with patch(
            "botocore.httpsession.URLLib3Session.send",
            side_effect=AssertionError("Unexpected network request"),
        ) as transport:
            session = boto3.session.Session(
                aws_access_key_id="testing",
                aws_secret_access_key="testing",
                aws_session_token="testing",
                region_name=PRIMARY,
            )
            client = session.client("ec2", region_name=PRIMARY)
            self.addCleanup(client.close)
            self.session.client.return_value = client
            with Stubber(client) as stubber:
                stubber.add_response(
                    "describe_regions", region_response(), {"AllRegions": True}
                )
                self.assertEqual(
                    discover_enabled_regions(self.session, PRIMARY), sorted(ENABLED)
                )
                stubber.assert_no_pending_responses()
            transport.assert_not_called()


class RegionFilteringTests(unittest.TestCase):
    def test_no_filters_selects_all_sorted_unique(self):
        self.assertEqual(filter_regions([*ENABLED, PRIMARY]), sorted(ENABLED))

    def test_inclusion_selects_only_requested_regions(self):
        self.assertEqual(filter_regions(ENABLED, ["us-west-2"]), ["us-west-2"])

    def test_exclusion_without_inclusion(self):
        self.assertEqual(
            filter_regions(ENABLED, excluded_regions=[PRIMARY]),
            ["us-east-2", "us-west-2"],
        )

    def test_exclusion_takes_precedence(self):
        self.assertEqual(
            filter_regions(ENABLED, [PRIMARY, "us-west-2"], [PRIMARY]),
            ["us-west-2"],
        )

    def test_unavailable_inclusions_are_rejected_even_if_excluded(self):
        with self.assertRaisesRegex(ValueError, "af-south-1, eu-west-1"):
            filter_regions(
                ENABLED, ["eu-west-1", "af-south-1"], ["af-south-1", "eu-west-1"]
            )

    def test_unknown_exclusion_does_not_remove_enabled_regions(self):
        self.assertEqual(
            filter_regions(ENABLED, excluded_regions=["af-south-1"]), sorted(ENABLED)
        )

    def test_empty_scope_is_rejected(self):
        for enabled, included, excluded in (
            ([], [], []),
            (ENABLED, [], ENABLED),
            (ENABLED, [PRIMARY], [PRIMARY]),
        ):
            with (
                self.subTest(enabled=enabled, included=included, excluded=excluded),
                self.assertRaisesRegex(ValueError, "empty scan scope"),
            ):
                filter_regions(enabled, included, excluded)


class ScanRegionTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.session.client.return_value.describe_regions.return_value = (
            region_response()
        )

    def select(self, multi=False, included=(), excluded=()):
        return get_scan_regions(
            self.session,
            primary_region=PRIMARY,
            multi_region_enabled=multi,
            included_regions=included,
            excluded_regions=excluded,
        )

    def test_single_region_does_not_discover(self):
        self.assertEqual(self.select(), [PRIMARY])
        self.session.client.assert_not_called()

    def test_single_region_explicitly_included(self):
        self.assertEqual(self.select(included=[PRIMARY]), [PRIMARY])
        self.session.client.assert_not_called()

    def test_single_region_excluded(self):
        with self.assertRaisesRegex(ValueError, "Primary region us-east-1 is excluded"):
            self.select(included=[PRIMARY], excluded=[PRIMARY])
        self.session.client.assert_not_called()

    def test_single_region_not_included(self):
        with self.assertRaisesRegex(
            ValueError, "Primary region us-east-1 is not included"
        ):
            self.select(included=["us-west-2"])
        self.session.client.assert_not_called()

    def test_multi_region_discovery_and_filtering(self):
        self.assertEqual(
            self.select(multi=True, included=ENABLED, excluded=[PRIMARY]),
            ["us-east-2", "us-west-2"],
        )
        self.session.client.assert_called_once_with("ec2", region_name=PRIMARY)
        self.session.client.return_value.describe_regions.assert_called_once_with(
            AllRegions=True
        )

    def test_none_filters_use_configured_defaults(self):
        with (
            patch("src.utils.regions.AWS_INCLUDED_REGIONS", [PRIMARY, "us-west-2"]),
            patch("src.utils.regions.AWS_EXCLUDED_REGIONS", [PRIMARY]),
        ):
            self.assertEqual(
                self.select(multi=True, included=None, excluded=None), ["us-west-2"]
            )

    def test_explicit_empty_filters_override_configured_defaults(self):
        with (
            patch("src.utils.regions.AWS_INCLUDED_REGIONS", [PRIMARY]),
            patch("src.utils.regions.AWS_EXCLUDED_REGIONS", [PRIMARY]),
        ):
            self.assertEqual(self.select(multi=True), sorted(ENABLED))

    def test_multi_region_discovery_failure_does_not_fallback(self):
        error = NoCredentialsError()
        self.session.client.return_value.describe_regions.side_effect = error
        with (
            self.assertLogs("src.utils.regions", level="ERROR"),
            self.assertRaises(NoCredentialsError) as raised,
        ):
            self.select(multi=True)
        self.assertIs(raised.exception, error)

    def test_multi_region_empty_scope_does_not_fallback(self):
        with self.assertRaisesRegex(ValueError, "empty scan scope"):
            self.select(multi=True, excluded=ENABLED)


if __name__ == "__main__":
    unittest.main()
