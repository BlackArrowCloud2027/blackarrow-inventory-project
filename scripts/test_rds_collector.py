"""Offline RDS discovery, tag retrieval, governance and pagination tests."""

import unittest
from datetime import UTC, datetime
from unittest.mock import Mock, patch

import boto3
from botocore.exceptions import ClientError, EndpointConnectionError
from botocore.stub import Stubber

from src.collectors.rds import collect_rds_instances

REGION = "us-east-1"
DB_ID = "test-database"
CREATED = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
TAGS = {
    "Name": "test-rds",
    "Environment": "dev",
    "Owner": "test-owner",
    "CostCenter": "test-cost-center",
}


def arn(db_id=DB_ID):
    return f"arn:aws:rds:{REGION}:123456789012:db:{db_id}"


def database(db_id=DB_ID, **overrides):
    """Return a fresh synthetic RDS response with a compliant standalone DB."""
    result = {
        "DBInstanceArn": arn(db_id),
        "DBInstanceIdentifier": db_id,
        "AvailabilityZone": f"{REGION}a",
        "Engine": "postgres",
        "EngineVersion": "16.4",
        "DBInstanceClass": "db.t3.medium",
        "DBInstanceStatus": "available",
        "AllocatedStorage": 100,
        "StorageType": "gp3",
        "Iops": 3000,
        "StorageThroughput": 125,
        "StorageEncrypted": True,
        "KmsKeyId": "arn:aws:kms:us-east-1:123456789012:key/test-key",
        "PubliclyAccessible": False,
        "MultiAZ": True,
        "BackupRetentionPeriod": 7,
        "DeletionProtection": True,
        "AutoMinorVersionUpgrade": True,
        "Endpoint": {"Address": "database.example.invalid", "Port": 5432},
        "DBSubnetGroup": {"VpcId": "vpc-0123456789abcdef0"},
        "InstanceCreateTime": CREATED,
        "TagList": [{"Key": k, "Value": v} for k, v in TAGS.items()],
    }
    result.update(overrides)
    return result


class RDSCollectorTests(unittest.TestCase):
    def setUp(self):
        self.session = Mock()
        self.client = self.session.client.return_value
        self.paginator = self.client.get_paginator.return_value

    def collect_pages(self, *pages):
        self.paginator.paginate.return_value = iter(pages)
        result = collect_rds_instances(self.session, REGION)
        self.session.client.assert_called_once_with("rds", region_name=REGION)
        self.client.get_paginator.assert_called_once_with("describe_db_instances")
        self.paginator.paginate.assert_called_once_with()
        return result

    def collect_databases(self, *databases):
        return self.collect_pages({"DBInstances": list(databases)})

    def test_compliant_standalone_complete_resource_schema(self):
        self.assertEqual(
            self.collect_databases(database()),
            [
                {
                    "resource_type": "RDS",
                    "resource_id": DB_ID,
                    "resource_arn": arn(),
                    "name": "test-rds",
                    "region": REGION,
                    "availability_zone": f"{REGION}a",
                    "engine": "postgres",
                    "engine_version": "16.4",
                    "instance_class": "db.t3.medium",
                    "state": "available",
                    "cluster_id": None,
                    "cluster_managed": False,
                    "allocated_storage_gb": 100,
                    "storage_type": "gp3",
                    "iops": 3000,
                    "storage_throughput": 125,
                    "encrypted": True,
                    "kms_key_id": "arn:aws:kms:us-east-1:123456789012:key/test-key",
                    "publicly_accessible": False,
                    "multi_az": True,
                    "backup_retention_days": 7,
                    "deletion_protection": True,
                    "auto_minor_version_upgrade": True,
                    "endpoint": "database.example.invalid",
                    "port": 5432,
                    "vpc_id": "vpc-0123456789abcdef0",
                    "create_time": CREATED.isoformat(),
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
        self.client.list_tags_for_resource.assert_not_called()

    def test_stopped_database(self):
        resource = self.collect_databases(database(DBInstanceStatus="stopped"))[0]
        self.assertEqual(resource["state"], "stopped")
        self.assertEqual(
            resource["findings"], ["Stopped RDS instance - review necessity"]
        )

    def test_unencrypted_database(self):
        resource = self.collect_databases(database(StorageEncrypted=False))[0]
        self.assertIs(resource["encrypted"], False)
        self.assertEqual(resource["findings"], ["RDS storage is not encrypted"])

    def test_public_database(self):
        resource = self.collect_databases(database(PubliclyAccessible=True))[0]
        self.assertIs(resource["publicly_accessible"], True)
        self.assertEqual(resource["findings"], ["RDS instance is publicly accessible"])

    def test_single_az_standalone(self):
        resource = self.collect_databases(database(MultiAZ=False))[0]
        self.assertEqual(
            resource["findings"],
            ["Single-AZ deployment - review availability requirements"],
        )

    def test_zero_backup_retention(self):
        resource = self.collect_databases(database(BackupRetentionPeriod=0))[0]
        self.assertEqual(resource["backup_retention_days"], 0)
        self.assertEqual(resource["findings"], ["Automated backups are disabled"])

    def test_positive_backup_retention_below_policy(self):
        resource = self.collect_databases(database(BackupRetentionPeriod=6))[0]
        self.assertEqual(
            resource["findings"], ["Backup retention is below project policy"]
        )

    def test_backup_retention_at_and_above_policy(self):
        resources = self.collect_databases(
            database(BackupRetentionPeriod=7),
            database("other-db", BackupRetentionPeriod=14),
        )
        self.assertEqual([r["backup_retention_days"] for r in resources], [7, 14])
        self.assertEqual([r["findings"] for r in resources], [[], []])

    def test_deletion_protection_disabled(self):
        resource = self.collect_databases(database(DeletionProtection=False))[0]
        self.assertEqual(resource["findings"], ["Deletion protection is disabled"])

    def test_cluster_managed_skips_standalone_checks(self):
        resource = self.collect_databases(
            database(
                DBClusterIdentifier="test-cluster",
                MultiAZ=False,
                BackupRetentionPeriod=0,
                DeletionProtection=False,
            )
        )[0]
        self.assertTrue(resource["cluster_managed"])
        self.assertEqual(resource["cluster_id"], "test-cluster")
        self.assertEqual(
            resource["findings"],
            ["Cluster-managed database - cluster-level review required"],
        )

    def test_cluster_managed_retains_instance_security_and_tag_findings(self):
        resource = self.collect_databases(
            database(
                DBClusterIdentifier="test-cluster",
                DBInstanceStatus="stopped",
                StorageEncrypted=False,
                PubliclyAccessible=True,
                TagList=[],
            )
        )[0]
        self.assertEqual(
            resource["findings"],
            [
                "Stopped RDS instance - review necessity",
                "RDS storage is not encrypted",
                "RDS instance is publicly accessible",
                "Cluster-managed database - cluster-level review required",
                "Missing required tags",
            ],
        )

    def test_all_standalone_findings_can_coexist(self):
        resource = self.collect_databases(
            database(
                DBInstanceStatus="stopped",
                StorageEncrypted=False,
                PubliclyAccessible=True,
                MultiAZ=False,
                BackupRetentionPeriod=0,
                DeletionProtection=False,
                TagList=[],
            )
        )[0]
        self.assertEqual(
            resource["findings"],
            [
                "Stopped RDS instance - review necessity",
                "RDS storage is not encrypted",
                "RDS instance is publicly accessible",
                "Single-AZ deployment - review availability requirements",
                "Automated backups are disabled",
                "Deletion protection is disabled",
                "Missing required tags",
            ],
        )

    def test_missing_tags_fall_back_to_api(self):
        db = database()
        tags = db.pop("TagList")
        self.client.list_tags_for_resource.return_value = {"TagList": tags}
        resource = self.collect_databases(db)[0]
        self.client.list_tags_for_resource.assert_called_once_with(ResourceName=arn())
        self.assertEqual(resource["tags"], TAGS)
        self.assertTrue(resource["tag_compliant"])

    def test_explicit_none_tag_list_falls_back_to_api(self):
        self.client.list_tags_for_resource.return_value = {"TagList": []}
        resource = self.collect_databases(database(TagList=None))[0]
        self.client.list_tags_for_resource.assert_called_once_with(ResourceName=arn())
        self.assertEqual(resource["missing_tags"], list(TAGS))
        self.assertFalse(resource["tag_compliant"])

    def test_empty_inline_tags_do_not_call_fallback(self):
        resource = self.collect_databases(database(TagList=[]))[0]
        self.client.list_tags_for_resource.assert_not_called()
        self.assertEqual(resource["name"], DB_ID)
        self.assertEqual(resource["missing_tags"], list(TAGS))
        self.assertEqual(resource["findings"], ["Missing required tags"])

    def test_tag_response_without_tag_list_defaults_to_empty(self):
        self.client.list_tags_for_resource.return_value = {}
        resource = self.collect_databases(database(TagList=None))[0]
        self.assertEqual(resource["tags"], {})
        self.assertFalse(resource["tag_compliant"])
        self.client.list_tags_for_resource.assert_called_once_with(ResourceName=arn())

    def test_blank_and_missing_required_tags(self):
        resource = self.collect_databases(
            database(
                TagList=[
                    {"Key": "Name", "Value": " "},
                    {"Key": "Environment", "Value": "dev"},
                    {"Key": "Owner"},
                ]
            )
        )[0]
        self.assertEqual(resource["missing_tags"], ["Name", "Owner", "CostCenter"])
        self.assertEqual(resource["tags"]["Owner"], "")
        self.assertFalse(resource["tag_compliant"])

    def test_missing_optional_metadata_preserves_unknown_values(self):
        resource = self.collect_databases(
            {"DBInstanceArn": arn(), "DBInstanceIdentifier": DB_ID, "TagList": []}
        )[0]
        self.assertEqual(resource["engine"], "unknown")
        self.assertEqual(resource["state"], "unknown")
        self.assertEqual(resource["name"], DB_ID)
        for field in (
            "encrypted",
            "publicly_accessible",
            "multi_az",
            "backup_retention_days",
            "deletion_protection",
            "endpoint",
            "port",
            "vpc_id",
            "create_time",
            "instance_class",
            "allocated_storage_gb",
        ):
            with self.subTest(field=field):
                self.assertIsNone(resource[field])
        self.assertEqual(resource["findings"], ["Missing required tags"])

    def test_empty_pages(self):
        self.assertEqual(self.collect_pages({}, {"DBInstances": []}), [])
        self.client.list_tags_for_resource.assert_not_called()

    def test_no_pages(self):
        self.assertEqual(self.collect_pages(), [])

    def test_multiple_databases_one_page(self):
        resources = self.collect_databases(database(), database("second-db"))
        self.assertEqual([r["resource_id"] for r in resources], [DB_ID, "second-db"])

    def test_multiple_mock_pages(self):
        resources = self.collect_pages(
            {"DBInstances": [database()]}, {}, {"DBInstances": [database("second-db")]}
        )
        self.assertEqual([r["resource_id"] for r in resources], [DB_ID, "second-db"])

    def test_describe_access_denied_is_logged_and_propagated(self):
        error = ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "Synthetic denial"}},
            "DescribeDBInstances",
        )
        self.paginator.paginate.side_effect = error
        with (
            self.assertLogs("src.collectors.rds", level="ERROR") as logs,
            self.assertRaises(ClientError) as caught,
        ):
            collect_rds_instances(self.session, REGION)
        self.assertIs(caught.exception, error)
        self.assertIn("Failed to collect RDS inventory", logs.output[0])

    def test_tag_retrieval_failure_propagates(self):
        error = ClientError(
            {"Error": {"Code": "AccessDenied", "Message": "Synthetic denial"}},
            "ListTagsForResource",
        )
        self.paginator.paginate.return_value = iter(
            [{"DBInstances": [database(), database("second-db", TagList=None)]}]
        )
        self.client.list_tags_for_resource.side_effect = error
        with (
            self.assertLogs("src.collectors.rds", level="ERROR"),
            self.assertRaises(ClientError) as caught,
        ):
            collect_rds_instances(self.session, REGION)
        self.assertIs(caught.exception, error)
        self.client.list_tags_for_resource.assert_called_once_with(
            ResourceName=arn("second-db")
        )

    def test_throttling_after_first_page_propagates(self):
        error = ClientError(
            {"Error": {"Code": "ThrottlingException", "Message": "Synthetic throttle"}},
            "DescribeDBInstances",
        )

        def pages():
            yield {"DBInstances": [database()]}
            raise error

        self.paginator.paginate.return_value = pages()
        with (
            self.assertLogs("src.collectors.rds", level="ERROR"),
            self.assertRaises(ClientError) as caught,
        ):
            collect_rds_instances(self.session, REGION)
        self.assertIs(caught.exception, error)

    def test_endpoint_failure_propagates(self):
        error = EndpointConnectionError(
            endpoint_url="https://rds.us-east-1.amazonaws.com"
        )
        self.paginator.paginate.side_effect = error
        with (
            self.assertLogs("src.collectors.rds", level="ERROR"),
            self.assertRaises(EndpointConnectionError) as caught,
        ):
            collect_rds_instances(self.session, REGION)
        self.assertIs(caught.exception, error)

    def test_missing_required_arn_is_not_silently_suppressed(self):
        self.paginator.paginate.return_value = iter(
            [{"DBInstances": [{"DBInstanceIdentifier": DB_ID}]}]
        )
        with self.assertRaises(KeyError) as caught:
            collect_rds_instances(self.session, REGION)
        self.assertEqual(caught.exception.args, ("DBInstanceArn",))

    def test_real_boto3_pagination_and_tag_fallback_offline(self):
        client = boto3.session.Session(
            aws_access_key_id="testing",
            aws_secret_access_key="testing",
            aws_session_token="testing",
            region_name=REGION,
        ).client("rds", endpoint_url="https://rds.us-east-1.amazonaws.com")
        self.addCleanup(client.close)
        self.session.client.return_value = client
        first = database()
        tags = first.pop("TagList")
        with (
            patch.object(
                client._endpoint.http_session,
                "send",
                side_effect=AssertionError("Unexpected network request"),
            ) as send,
            Stubber(client) as stubber,
        ):
            stubber.add_response(
                "describe_db_instances",
                {"DBInstances": [first], "Marker": "page-2"},
                {},
            )
            stubber.add_response(
                "list_tags_for_resource", {"TagList": tags}, {"ResourceName": arn()}
            )
            stubber.add_response(
                "describe_db_instances",
                {"DBInstances": [database("second-db")]},
                {"Marker": "page-2"},
            )
            resources = collect_rds_instances(self.session, REGION)
            stubber.assert_no_pending_responses()
            send.assert_not_called()
        self.session.client.assert_called_once_with("rds", region_name=REGION)
        self.assertEqual([r["resource_id"] for r in resources], [DB_ID, "second-db"])
        self.assertTrue(all(r["tag_compliant"] for r in resources))


if __name__ == "__main__":
    unittest.main()
