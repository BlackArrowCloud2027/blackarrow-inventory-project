from collections import Counter, defaultdict
from datetime import UTC, datetime

from src.analysis.rules import SEVERITY_ORDER, classify_finding
from src.config import REQUIRED_TAGS
from src.utils.pricing import estimate_ebs_monthly_cost


def analyze_findings(inventory):
    """Classify and prioritize resource findings."""

    findings = []

    for resource in inventory:
        for message in resource.get("findings", []):
            classification = classify_finding(message)

            findings.append(
                {
                    **classification,
                    "resource_type": resource.get("resource_type"),
                    "resource_id": resource.get("resource_id"),
                    "resource_name": resource.get("name"),
                    "region": resource.get("region"),
                    "owner": resource.get("owner") or "Unassigned",
                    "message": message,
                }
            )

    findings.sort(
        key=lambda finding: (
            SEVERITY_ORDER[finding["severity"]],
            finding["finding_id"],
            finding.get("resource_id") or "",
        )
    )

    return findings


def analyze_tag_compliance(inventory):
    """Calculate tagging compliance and assessment coverage."""

    total = len(inventory)

    compliant = sum(resource.get("tag_compliant") is True for resource in inventory)

    noncompliant = sum(resource.get("tag_compliant") is False for resource in inventory)

    unknown = total - compliant - noncompliant
    evaluated = compliant + noncompliant

    missing_tags = Counter()

    for resource in inventory:
        if resource.get("tag_compliant") is False:
            missing_tags.update(resource.get("missing_tags", []))

    return {
        "total_resources": total,
        "evaluated_resources": evaluated,
        "compliant_resources": compliant,
        "noncompliant_resources": noncompliant,
        "unknown_resources": unknown,
        "compliance_percentage": (
            round(compliant / evaluated * 100, 2) if evaluated else None
        ),
        "assessment_coverage_percentage": (
            round(evaluated / total * 100, 2) if total else None
        ),
        "missing_tag_counts": {tag: missing_tags.get(tag, 0) for tag in REQUIRED_TAGS},
    }


def analyze_ownership(inventory, field):
    """Group resources by owner or cost center."""

    groups = defaultdict(
        lambda: {
            "resource_count": 0,
            "estimated_ebs_storage_cost_usd": 0.0,
            "unpriced_ebs_volumes": 0,
        }
    )

    for resource in inventory:
        value = resource.get(field)

        group_name = (
            value.strip() if isinstance(value, str) and value.strip() else "Unassigned"
        )

        group = groups[group_name]
        group["resource_count"] += 1

        if resource.get("resource_type") == "EBS":
            cost = resource.get("estimated_monthly_storage_cost_usd")

            if cost is None:
                group["unpriced_ebs_volumes"] += 1
            else:
                group["estimated_ebs_storage_cost_usd"] += cost

    results = {}

    for name, group in sorted(groups.items()):
        group["estimated_ebs_storage_cost_usd"] = round(
            group["estimated_ebs_storage_cost_usd"], 2
        )

        results[name] = group

    return results


def analyze_finops(inventory):
    """Identify estimated EBS cost optimization opportunities."""

    opportunities = []
    total_storage_cost = 0.0
    unpriced_volumes = 0

    for resource in inventory:
        if resource.get("resource_type") != "EBS":
            continue

        current_cost = resource.get("estimated_monthly_storage_cost_usd")

        if current_cost is None:
            unpriced_volumes += 1
        else:
            total_storage_cost += current_cost

        unattached = (
            resource.get("state") == "available"
            and resource.get("attachment_count") == 0
        )

        if unattached:
            opportunities.append(
                {
                    "opportunity_id": "FIN-002",
                    "resource_id": resource.get("resource_id"),
                    "region": resource.get("region"),
                    "recommendation": (
                        "Review unattached volume for potential removal."
                    ),
                    "estimated_monthly_savings_usd": current_cost,
                    "estimated_annual_savings_usd": (
                        round(current_cost * 12, 2)
                        if current_cost is not None
                        else None
                    ),
                }
            )

            # Prevent double-counting removal and migration savings.
            continue

        if resource.get("volume_type") == "gp2":
            target_cost = estimate_ebs_monthly_cost(
                "gp3",
                resource.get("size_gb", 0),
                resource.get("region"),
            )

            savings = None

            if current_cost is not None and target_cost is not None:
                savings = round(
                    max(current_cost - target_cost, 0),
                    2,
                )

            opportunities.append(
                {
                    "opportunity_id": "FIN-003",
                    "resource_id": resource.get("resource_id"),
                    "region": resource.get("region"),
                    "recommendation": ("Evaluate migration from gp2 to gp3."),
                    "estimated_monthly_savings_usd": savings,
                    "estimated_annual_savings_usd": (
                        round(savings * 12, 2) if savings is not None else None
                    ),
                }
            )

    opportunities.sort(
        key=lambda opportunity: (
            opportunity["estimated_monthly_savings_usd"] is not None,
            opportunity["estimated_monthly_savings_usd"] or 0,
        ),
        reverse=True,
    )

    monthly_savings = round(
        sum(
            opportunity["estimated_monthly_savings_usd"]
            for opportunity in opportunities
            if opportunity["estimated_monthly_savings_usd"] is not None
        ),
        2,
    )

    unpriced_opportunities = sum(
        opportunity["estimated_monthly_savings_usd"] is None
        for opportunity in opportunities
    )

    return {
        "estimated_monthly_ebs_storage_cost_usd": round(total_storage_cost, 2),
        "estimated_monthly_savings_usd": monthly_savings,
        "estimated_annual_savings_usd": round(monthly_savings * 12, 2),
        "unpriced_ebs_volumes": unpriced_volumes,
        "unpriced_opportunities": unpriced_opportunities,
        "opportunity_count": len(opportunities),
        "opportunities": opportunities,
        "estimate_scope": (
            "Illustrative EBS storage-only estimates. "
            "Excludes IOPS, throughput, snapshots, discounts "
            "and remediation costs."
        ),
    }


def analyze_inventory(inventory):
    """Generate consolidated inventory and governance analysis."""

    findings = analyze_findings(inventory)

    severity_counts = Counter(finding["severity"] for finding in findings)

    category_counts = Counter(finding["category"] for finding in findings)

    resource_counts = Counter(
        resource.get("resource_type", "Unknown") for resource in inventory
    )

    return {
        "generated_at": datetime.now(UTC).isoformat(),
        "total_resources": len(inventory),
        "resource_counts": dict(resource_counts),
        "total_findings": len(findings),
        "severity_counts": {
            severity: severity_counts.get(severity, 0) for severity in SEVERITY_ORDER
        },
        "category_counts": dict(category_counts),
        "tag_compliance": analyze_tag_compliance(inventory),
        "ownership": analyze_ownership(inventory, "owner"),
        "cost_centers": analyze_ownership(inventory, "cost_center"),
        "finops": analyze_finops(inventory),
        "findings": findings,
    }
