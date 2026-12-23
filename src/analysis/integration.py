from src.analysis.regional import analyze_regional_inventory


def attach_regional_analysis(analysis, inventory, scan=None):
    """Attach regional analysis and collection coverage."""

    scan = scan or analysis.get("inventory_scan") or {}

    selected_regions = scan.get(
        "selected_regions",
        [],
    )

    coverage = scan.get("scan_coverage", {})

    regional_coverage = coverage.get(
        "regional_coverage",
        {},
    )

    s3_coverage = coverage.get(
        "service_coverage",
        {},
    ).get("S3")

    regional_analysis = analyze_regional_inventory(
        inventory=inventory,
        findings=analysis["findings"],
        opportunities=analysis["finops"]["opportunities"],
        selected_regions=selected_regions,
    )

    for region, details in regional_analysis.items():
        details["selected_for_regional_scan"] = region in selected_regions

        details["scan_coverage"] = regional_coverage.get(region)

        details["s3_account_wide_coverage"] = s3_coverage

        details["regional_scan_status"] = (
            regional_coverage[region]["overall_status"]
            if region in regional_coverage
            else "NOT_SCANNED"
        )

    scan_summary = scan.get("scan_summary", {})

    inventory_status = scan_summary.get(
        "overall_status",
        "UNKNOWN",
    )

    analysis["regional_analysis"] = regional_analysis

    analysis["assessment_scope"] = {
        "inventory_status": inventory_status,
        "all_collectors_succeeded": (inventory_status == "SUCCESS"),
        "selected_regions": selected_regions,
        "regional_group_count": len(regional_analysis),
        "scan_success_percentage": scan_summary.get("scan_success_percentage"),
        "s3_discovery_scope": "account-wide",
        "assessment_basis": "successfully collected resources",
        "pricing_scope": analysis["finops"]["estimate_scope"],
    }

    return analysis
