import logging
import sys

from botocore.exceptions import BotoCoreError, ClientError

from src.analysis.engine import analyze_inventory
from src.analysis.integration import attach_regional_analysis
from src.config import PROJECT_NAME
from src.inventory import run_inventory
from src.utils.reporting import generate_reports

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

logger = logging.getLogger(__name__)

EXIT_SUCCESS = 0
EXIT_PARTIAL = 1
EXIT_FAILURE = 2


def print_section(title):
    """Print a formatted console section."""

    print()
    print("=" * 70)
    print(title)
    print("=" * 70)


def format_percentage(value):
    """Format percentage values safely."""

    if value is None:
        return "N/A"

    return f"{value:.2f}%"


def format_currency(value):
    """Format currency values safely."""

    if value is None:
        return "N/A"

    return f"${value:,.2f}"


def print_scan_summary(result):
    """Display inventory execution statistics."""

    summary = result["scan_summary"]

    print_section("INVENTORY EXECUTION SUMMARY")

    print(f"Project: {result['project_name']}")
    print(f"AWS account: {result['account_id']}")
    print(f"Primary region: {result['primary_region']}")
    print(f"Selected regions: {result['selected_region_count']}")
    print("Region scope: " + ", ".join(result["selected_regions"]))
    print(f"Started at: {result['started_at']}")
    print(f"Completed at: {result['completed_at']}")
    print(f"Duration: {result['duration_seconds']:.3f} seconds")

    print(f"Overall status: {summary['overall_status']}")
    print(f"Total scans: {summary['total_scans']}")
    print(f"Successful scans: {summary['successful_scans']}")
    print(f"Failed scans: {summary['failed_scans']}")

    print("Scan coverage: " + format_percentage(summary["scan_success_percentage"]))

    print(f"Resources collected: {result['total_resources']}")


def print_scan_coverage(result):
    """Display regional and service-level scan coverage."""

    coverage = result["scan_coverage"]

    print_section("REGIONAL SCAN COVERAGE")

    for region, summary in coverage["regional_coverage"].items():
        percentage = format_percentage(summary["scan_success_percentage"])

        print(
            f"{region:<20} "
            f"{summary['overall_status']:<10} "
            f"{summary['successful_scans']}/"
            f"{summary['total_scans']} scans "
            f"({percentage})"
        )

    print_section("SERVICE-LEVEL SCAN COVERAGE")

    for service, summary in coverage["service_coverage"].items():
        percentage = format_percentage(summary["scan_success_percentage"])

        print(
            f"{service:<20} "
            f"{summary['overall_status']:<10} "
            f"{summary['successful_scans']}/"
            f"{summary['total_scans']} scans "
            f"({percentage})"
        )

    print_section("FAILED COLLECTOR EXECUTIONS")

    failed_scans = coverage["failed_scan_details"]

    if not failed_scans:
        print("No collector execution failures.")

    for failure in failed_scans:
        error = failure["error"] or {}

        print(
            f"Service: {failure['service']} | "
            f"Region: {failure['region']} | "
            f"Scope: {failure['scope']} | "
            f"Error: {error.get('error_code', 'Unknown')}"
        )

    print_section("SUCCESSFUL EMPTY SCANS")

    empty_scans = coverage["successful_empty_scans"]

    if not empty_scans:
        print("No successful empty scans.")

    for scan in empty_scans:
        print(
            f"Service: {scan['service']} | "
            f"Region: {scan['region']} | "
            f"Scope: {scan['scope']}"
        )


def print_resource_distribution(result):
    """Display discovered resource distribution."""

    distribution = result["resource_distribution"]

    print_section("RESOURCES BY AWS SERVICE")

    for service, count in distribution["resources_by_service"].items():
        print(f"{service:<20} {count:>8}")

    print_section("RESOURCES BY AWS REGION")

    for region, count in distribution["resources_by_region"].items():
        print(f"{region:<20} {count:>8}")

    print()
    print(
        "S3 discovery is account-wide and may include "
        "buckets outside the selected regional scan scope."
    )


def print_governance_summary(analysis):
    """Display centralized governance analysis."""

    print_section("GOVERNANCE AND SECURITY ANALYSIS")

    print(f"Total resources analyzed: {analysis['total_resources']}")

    print(f"Total findings: {analysis['total_findings']}")

    print()
    print("Findings by severity:")

    for severity, count in analysis["severity_counts"].items():
        print(f"{severity:<20} {count:>8}")

    print()
    print("Findings by category:")

    for category, count in analysis["category_counts"].items():
        print(f"{category:<25} {count:>8}")


def print_tag_compliance(analysis):
    """Display tagging and assessment coverage."""

    compliance = analysis["tag_compliance"]

    print_section("TAG COMPLIANCE SUMMARY")

    print(f"Compliant resources: {compliance['compliant_resources']}")

    print(f"Noncompliant resources: {compliance['noncompliant_resources']}")

    print(f"Unknown compliance: {compliance['unknown_resources']}")

    print("Tag compliance: " + format_percentage(compliance["compliance_percentage"]))

    print(
        "Tag assessment coverage: "
        + format_percentage(compliance["assessment_coverage_percentage"])
    )

    print()
    print("Missing required tags:")

    for tag, count in compliance["missing_tag_counts"].items():
        print(f"{tag:<20} {count:>8}")


def print_ownership_summary(analysis):
    """Display resource ownership and cost centers."""

    print_section("RESOURCE OWNERSHIP")

    for owner, details in analysis["ownership"].items():
        print(f"{owner:<30} {details['resource_count']:>8} resources")

    print_section("RESOURCE COST CENTERS")

    for cost_center, details in analysis["cost_centers"].items():
        print(f"{cost_center:<30} {details['resource_count']:>8} resources")


def print_finops_summary(analysis):
    """Display estimated FinOps costs and opportunities."""

    finops = analysis["finops"]

    print_section("FINOPS COST OPTIMIZATION")

    print(
        "Estimated monthly EBS storage cost: "
        + format_currency(finops["estimated_monthly_ebs_storage_cost_usd"])
    )

    print(
        "Estimated monthly savings: "
        + format_currency(finops["estimated_monthly_savings_usd"])
    )

    print(
        "Estimated annual savings: "
        + format_currency(finops["estimated_annual_savings_usd"])
    )

    print(f"Optimization opportunities: {finops['opportunity_count']}")

    print(f"Unpriced EBS volumes: {finops['unpriced_ebs_volumes']}")

    print(f"Unpriced opportunities: {finops['unpriced_opportunities']}")

    print()
    print(f"Estimate scope: {finops['estimate_scope']}")


def print_prioritized_findings(analysis):
    """Display prioritized governance findings."""

    print_section("PRIORITIZED FINDINGS")

    findings = analysis["findings"]

    if not findings:
        print("No findings identified in collected resources.")

    for finding in findings:
        print(
            f"[{finding['severity']}] "
            f"{finding['finding_id']} | "
            f"{finding['resource_type']} | "
            f"{finding['resource_id']} | "
            f"{finding.get('region') or 'Unknown'}"
        )

        print(f"  Finding: {finding['message']}")
        print(f"  Recommendation: {finding['recommendation']}")


def print_regional_summary(analysis):
    """Display regional governance and FinOps summaries."""

    print_section("REGIONAL GOVERNANCE AND FINOPS")

    regional = analysis["regional_analysis"]

    if not regional:
        print("No regional resource groups available.")

    for region, details in regional.items():
        governance = details["governance"]
        tagging = details["tag_compliance"]
        finops = details["finops"]

        coverage = details.get("scan_coverage") or {}

        print()
        print(f"Region: {region}")

        print(f"Regional scan status: {details['regional_scan_status']}")

        print(
            "Regional scan coverage: "
            + format_percentage(coverage.get("scan_success_percentage"))
        )

        print(f"Resources collected: {details['total_resources']}")

        print(f"Governance findings: {governance['total_findings']}")

        print("Tag compliance: " + format_percentage(tagging["compliance_percentage"]))

        print(
            "Known monthly EBS storage cost: "
            + format_currency(finops["estimated_monthly_ebs_storage_cost_usd"])
        )

        print(
            "Known monthly savings: "
            + format_currency(finops["estimated_monthly_savings_usd"])
        )

        print(
            "Known annual savings: "
            + format_currency(finops["estimated_annual_savings_usd"])
        )

        print(f"Unpriced EBS volumes: {finops['unpriced_ebs_volumes']}")

        print(
            "EBS pricing coverage: "
            + format_percentage(finops["pricing_coverage_percentage"])
        )

    print()
    print("Regional metrics describe collected resources and known pricing only.")


def print_report_summary(report_results):
    """Display generated inventory reports."""

    print_section("GENERATED REPORTS")

    print(f"Report directory: {report_results['report_directory']}")

    print(f"Reports generated: {report_results['report_count']}")

    for file_path in report_results["files"]:
        print(f"  - {file_path}")


def main():
    """Execute the complete inventory application."""

    logger.info("Starting project: %s", PROJECT_NAME)

    try:
        result = run_inventory()

    except (ClientError, BotoCoreError, ValueError):
        logger.exception("Inventory initialization or execution failed")

        return EXIT_FAILURE

    print_scan_summary(result)
    print_scan_coverage(result)
    print_resource_distribution(result)

    scan_status = result["scan_summary"]["overall_status"]

    if scan_status == "FAILED":
        logger.error(
            "All collector executions failed. Governance reports will not be generated."
        )

        return EXIT_FAILURE

    if scan_status == "PARTIAL":
        logger.warning(
            "Inventory coverage is incomplete. "
            "Analysis is limited to collected resources."
        )

    inventory = result["inventory"]

    try:
        logger.info("Starting centralized inventory analysis")

        analysis = analyze_inventory(inventory)

        analysis["inventory_scan"] = {
            "account_id": result["account_id"],
            "primary_region": result["primary_region"],
            "selected_regions": result["selected_regions"],
            "selected_region_count": result["selected_region_count"],
            "started_at": result["started_at"],
            "completed_at": result["completed_at"],
            "duration_seconds": result["duration_seconds"],
            "scan_summary": result["scan_summary"],
            "scan_coverage": result["scan_coverage"],
            "resource_distribution": result["resource_distribution"],
            "scan_results": result["scan_results"],
        }

        attach_regional_analysis(
            analysis,
            inventory,
        )

        print_governance_summary(analysis)
        print_tag_compliance(analysis)
        print_ownership_summary(analysis)
        print_finops_summary(analysis)
        print_regional_summary(analysis)
        print_prioritized_findings(analysis)

        logger.info("Generating inventory and governance reports")

        report_results = generate_reports(
            inventory,
            analysis,
        )

    except Exception:
        logger.exception("Inventory analysis or report generation failed")

        return EXIT_FAILURE

    print_report_summary(report_results)

    print_section("APPLICATION EXECUTION STATUS")

    if scan_status == "PARTIAL":
        print("Status: PARTIAL")
        print("Reports contain successfully collected resources only.")
        print(
            "Review failed collector executions before "
            "making governance or FinOps decisions."
        )
        print(f"Exit code: {EXIT_PARTIAL}")

        return EXIT_PARTIAL

    print("Status: SUCCESS")
    print("Inventory application completed successfully.")
    print(f"Exit code: {EXIT_SUCCESS}")

    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(main())
