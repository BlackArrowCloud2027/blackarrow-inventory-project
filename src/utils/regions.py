import logging

from botocore.exceptions import BotoCoreError, ClientError

from src.config import (
    AWS_ENABLED_REGION_STATUSES,
    AWS_EXCLUDED_REGIONS,
    AWS_INCLUDED_REGIONS,
    AWS_REGION,
    MULTI_REGION_ENABLED,
)

logger = logging.getLogger(__name__)


def discover_enabled_regions(session, primary_region=AWS_REGION):
    """Discover AWS regions enabled for the current account."""

    logger.info(
        "Discovering enabled AWS regions using %s",
        primary_region,
    )

    ec2 = session.client(
        "ec2",
        region_name=primary_region,
    )

    try:
        response = ec2.describe_regions(AllRegions=True)

    except (ClientError, BotoCoreError):
        logger.exception("AWS region discovery failed")
        raise

    enabled_regions = sorted(
        {
            region["RegionName"]
            for region in response.get("Regions", [])
            if region.get("OptInStatus") in AWS_ENABLED_REGION_STATUSES
        }
    )

    logger.info(
        "Discovered %s enabled AWS regions",
        len(enabled_regions),
    )

    return enabled_regions


def filter_regions(
    enabled_regions,
    included_regions=None,
    excluded_regions=None,
):
    """Apply region inclusion and exclusion policies."""

    enabled = set(enabled_regions)
    included = set(included_regions or [])
    excluded = set(excluded_regions or [])

    unavailable = included - enabled

    if unavailable:
        raise ValueError(
            "Requested regions are unavailable or not enabled: "
            + ", ".join(sorted(unavailable))
        )

    selected = enabled & included if included else enabled

    # Exclusion takes precedence over inclusion.
    selected -= excluded

    if not selected:
        raise ValueError("Region filtering produced an empty scan scope.")

    return sorted(selected)


def get_scan_regions(
    session,
    primary_region=AWS_REGION,
    multi_region_enabled=MULTI_REGION_ENABLED,
    included_regions=None,
    excluded_regions=None,
):
    """Determine the regions selected for inventory collection."""

    if included_regions is None:
        included_regions = AWS_INCLUDED_REGIONS

    if excluded_regions is None:
        excluded_regions = AWS_EXCLUDED_REGIONS

    if not multi_region_enabled:
        if primary_region in excluded_regions:
            raise ValueError(f"Primary region {primary_region} is excluded.")

        if included_regions and primary_region not in included_regions:
            raise ValueError(f"Primary region {primary_region} is not included.")

        logger.info(
            "Single-region inventory enabled: %s",
            primary_region,
        )

        return [primary_region]

    enabled_regions = discover_enabled_regions(
        session,
        primary_region,
    )

    selected_regions = filter_regions(
        enabled_regions,
        included_regions,
        excluded_regions,
    )

    logger.info(
        "Selected %s AWS regions for inventory: %s",
        len(selected_regions),
        ", ".join(selected_regions),
    )

    return selected_regions
