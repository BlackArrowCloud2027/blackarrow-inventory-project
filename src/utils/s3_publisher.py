import json
import logging
from pathlib import Path

import boto3

from src.config import AWS_REGION
from src.utils.reporting import REPORT_FILENAMES

logger = logging.getLogger(__name__)


def publish_reports_to_s3(
    report_results,
    bucket,
    prefix,
    scan_status,
    s3_client=None,
):
    """Publish a validated report set to Amazon S3."""

    if not bucket or not bucket.strip():
        raise ValueError("REPORT_BUCKET must be configured.")

    if scan_status not in {"SUCCESS", "PARTIAL"}:
        raise ValueError("Inventory status is not publishable.")

    directory = Path(report_results["report_directory"]).resolve()

    files = [Path(file_path).resolve() for file_path in report_results["files"]]

    expected = set(REPORT_FILENAMES)

    if (
        len(files) != len(expected)
        or report_results["report_count"] != len(expected)
        or {path.name for path in files} != expected
    ):
        raise ValueError("Report set is incomplete or invalid.")

    for file_path in files:
        if file_path.parent != directory:
            raise ValueError("Invalid report file location.")

        if not file_path.is_file() or file_path.stat().st_size == 0:
            raise ValueError(f"Invalid report file: {file_path.name}")

    if s3_client is None:
        s3_client = boto3.client(
            "s3",
            region_name=AWS_REGION,
        )

    run_prefix = "/".join(part for part in (prefix.strip("/"), directory.name) if part)

    uploaded_objects = []

    content_types = {
        ".json": "application/json",
        ".csv": "text/csv",
    }

    for file_path in files:
        object_key = f"{run_prefix}/{file_path.name}"

        logger.info(
            "Publishing report: %s",
            file_path.name,
        )

        with file_path.open("rb") as report_file:
            s3_client.put_object(
                Bucket=bucket,
                Key=object_key,
                Body=report_file,
                ContentType=content_types.get(
                    file_path.suffix,
                    "application/octet-stream",
                ),
            )

        uploaded_objects.append(object_key)

    manifest = {
        "publication_status": "COMPLETE",
        "inventory_status": scan_status,
        "report_count": len(uploaded_objects),
        "objects": uploaded_objects,
    }

    manifest_key = f"{run_prefix}/_manifest.json"

    s3_client.put_object(
        Bucket=bucket,
        Key=manifest_key,
        Body=json.dumps(manifest, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    logger.info(
        "S3 publication completed | Reports: %s",
        len(uploaded_objects),
    )

    return {
        "bucket": bucket,
        "prefix": run_prefix,
        "uploaded_report_count": len(uploaded_objects),
        "uploaded_objects": uploaded_objects,
        "manifest_key": manifest_key,
    }
