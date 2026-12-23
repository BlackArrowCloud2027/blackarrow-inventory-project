from collections import Counter, defaultdict

from src.config import REQUIRED_TAGS


def group_resources_by_region(inventory):
    """Group collected AWS resources by physical region."""

    regional_inventory = defaultdict(list)

    for resource in inventory:
        region = resource.get("region") or "Unknown"

        regional_inventory[region].append(resource)

    return dict(sorted(regional_inventory.items()))


def group_findings_by_region(findings):
    """Group governance findings by AWS region."""

    regional_findings = defaultdict(list)

    for finding in findings:
        region = finding.get("region") or "Unknown"

        regional_findings[region].append(finding)

    return dict(sorted(regional_findings.items()))


def group_opportunities_by_region(opportunities):
    """Group FinOps opportunities by AWS region."""

    regional_opportunities = defaultdict(list)

    for opportunity in opportunities:
        region = opportunity.get("region") or "Unknown"

        regional_opportunities[region].append(opportunity)

    return dict(sorted(regional_opportunities.items()))


def calculate_percentage(numerator, denominator):
    """Calculate a percentage when the denominator is known."""

    if denominator == 0:
        return None

    return round(numerator / denominator * 100, 2)


def analyze_regional_tagging(resources):
    """Calculate regional tag compliance statistics."""

    compliant = sum(resource.get("tag_compliant") is True for resource in resources)

    noncompliant = sum(resource.get("tag_compliant") is False for resource in resources)

    total_resources = len(resources)

    evaluated = compliant + noncompliant

    unknown = total_resources - evaluated

    missing_tags = Counter(
        tag
        for resource in resources
        if resource.get("tag_compliant") is False
        for tag in resource.get("missing_tags", [])
    )

    return {
        "total_resources": total_resources,
        "evaluated_resources": evaluated,
        "compliant_resources": compliant,
        "noncompliant_resources": noncompliant,
        "unknown_resources": unknown,
        "compliance_percentage": calculate_percentage(
            compliant,
            evaluated,
        ),
        "assessment_coverage_percentage": (
            calculate_percentage(
                evaluated,
                total_resources,
            )
        ),
        "missing_tag_counts": {tag: missing_tags.get(tag, 0) for tag in REQUIRED_TAGS},
    }


def analyze_regional_finops(resources, opportunities):
    """Calculate known regional EBS costs and savings."""

    ebs_volumes = [
        resource for resource in resources if resource.get("resource_type") == "EBS"
    ]

    priced_volumes = [
        volume
        for volume in ebs_volumes
        if volume.get("estimated_monthly_storage_cost_usd") is not None
    ]

    priced_opportunities = [
        opportunity
        for opportunity in opportunities
        if opportunity.get("estimated_monthly_savings_usd") is not None
    ]

    monthly_storage_cost = round(
        sum(volume["estimated_monthly_storage_cost_usd"] for volume in priced_volumes),
        2,
    )

    monthly_savings = round(
        sum(
            opportunity["estimated_monthly_savings_usd"]
            for opportunity in priced_opportunities
        ),
        2,
    )

    annual_savings = round(
        sum(
            opportunity["estimated_annual_savings_usd"]
            for opportunity in priced_opportunities
        ),
        2,
    )

    return {
        "total_ebs_volumes": len(ebs_volumes),
        "priced_ebs_volumes": len(priced_volumes),
        "unpriced_ebs_volumes": (len(ebs_volumes) - len(priced_volumes)),
        "estimated_monthly_ebs_storage_cost_usd": (monthly_storage_cost),
        "estimated_monthly_savings_usd": (monthly_savings),
        "estimated_annual_savings_usd": (annual_savings),
        "opportunity_count": len(opportunities),
        "unpriced_opportunities": (len(opportunities) - len(priced_opportunities)),
        "pricing_coverage_percentage": (
            calculate_percentage(
                len(priced_volumes),
                len(ebs_volumes),
            )
        ),
    }


def analyze_regional_findings(findings):
    """Summarize governance findings within a region."""

    severity_counts = Counter(finding["severity"] for finding in findings)

    category_counts = Counter(finding["category"] for finding in findings)

    return {
        "total_findings": len(findings),
        "severity_counts": {
            severity: severity_counts.get(severity, 0)
            for severity in (
                "CRITICAL",
                "HIGH",
                "MEDIUM",
                "LOW",
                "INFORMATIONAL",
            )
        },
        "category_counts": dict(sorted(category_counts.items())),
    }


def analyze_regional_ownership(resources, field):
    """Summarize ownership or cost-center distribution."""

    distribution = Counter(
        (resource.get(field) or "").strip() or "Unassigned" for resource in resources
    )

    return dict(sorted(distribution.items()))


def analyze_regional_inventory(
    inventory,
    findings,
    opportunities,
    selected_regions=None,
):
    """Generate governance and FinOps analysis by region."""

    resources_by_region = group_resources_by_region(inventory)

    findings_by_region = group_findings_by_region(findings)

    opportunities_by_region = group_opportunities_by_region(opportunities)

    regions = sorted(
        set(resources_by_region)
        | set(findings_by_region)
        | set(opportunities_by_region)
        | set(selected_regions or [])
    )

    regional_analysis = {}

    for region in regions:
        resources = resources_by_region.get(
            region,
            [],
        )

        region_findings = findings_by_region.get(
            region,
            [],
        )

        region_opportunities = opportunities_by_region.get(region, [])

        resource_counts = Counter(
            resource.get("resource_type", "Unknown") for resource in resources
        )

        regional_analysis[region] = {
            "region": region,
            "total_resources": len(resources),
            "resource_counts": dict(sorted(resource_counts.items())),
            "governance": analyze_regional_findings(region_findings),
            "tag_compliance": analyze_regional_tagging(resources),
            "finops": analyze_regional_finops(
                resources,
                region_opportunities,
            ),
            "ownership": analyze_regional_ownership(
                resources,
                "owner",
            ),
            "cost_centers": analyze_regional_ownership(
                resources,
                "cost_center",
            ),
        }

    return regional_analysis
