# Phase 12 — AWS Application Deployment Validation

**Black Arrow | AWS Resource Inventory & FinOps Automation**  
Validation window: December 23–25, 2026.  
Environment: authorized personal AWS lab, `dev`, `us-east-1`.  
Status: live validation complete; documentation and Git publication checkpoint pending.

## Deployment and configuration

The Phase 11 implementation was published to `main` at `e030a5b`. Phase 12 validation is performed on `feature/aws-deployment`. Terraform recorded 16 application resources after the initial deployment, in addition to six separate remote-state bootstrap resources. The live Lambda configuration is Active with a successful last update, Python 3.13, x86_64, 512 MB memory and ephemeral storage, 300-second timeout, and the `src.lambda_handler.lambda_handler` handler. The deployed package hash was verified by the invocation script before execution.

| Module | Managed resources |
|---|---:|
| Report storage | 7 |
| IAM | 4 |
| Lambda | 1 |
| Monitoring | 4 |
| Application total | 16 |
| Bootstrap (separate root) | 6 |
| Total | 22 |

Initial application plan: 16 additions, 0 changes, 0 destroys. Saved post-deployment drift plan: no changes. The latter describes the time of the plan, not continuous drift monitoring. No additional apply was required.

## Live security verification

The reusable security script returned 21 passing checks:

| Check | Result |
|---|---|
| AWS account | PASS |
| All four S3 public access blocks | PASS |
| S3 versioning | PASS |
| S3 object ownership | PASS |
| S3 default encryption | PASS |
| S3 policy not public | PASS |
| HTTPS deny statement present | PASS |
| HTTPS deny scope | PASS |
| Lambda runtime and readiness | PASS |
| Lambda execution role association | PASS |
| IAM role identity and trust statement count | PASS |
| Lambda service trust | PASS |
| Three expected inline policies | PASS |
| No attached managed policies | PASS |
| Inventory discovery statements | PASS |
| EC2/EBS discovery policy | PASS |
| RDS discovery policy | PASS |
| S3 bucket discovery policy | PASS |
| S3 bucket configuration discovery policy | PASS |
| S3 publication action and scope | PASS |
| CloudWatch logging actions and scope | PASS |

The two enabled lifecycle rules cover `inventory/`: 90-day current object expiration, 30-day noncurrent version expiration, seven-day incomplete multipart cleanup, and expired delete marker removal. Actual lifecycle processing is asynchronous.

| IAM simulation | Observed decision |
|---|---|
| PutObject within designated report prefix | allowed |
| GetObject within report prefix | implicitDeny |
| DeleteObject within report prefix | implicitDeny |
| PutObject outside report prefix | implicitDeny |

Policy simulation is not exhaustive effective authorization testing. The first live invocation separately establishes that the exercised discovery, logging and publication calls worked. Backup protection and deployment authorization were user-confirmed; backup contents are not included.

## First live invocation

| Metric | Observed |
|---|---:|
| HTTP status | 200 |
| FunctionError | absent |
| Executed version | $LATEST |
| Inventory status | SUCCESS |
| Schema | 1.1 |
| Selected regions | us-east-1, us-east-2, us-west-2 |
| Total / successful / failed scans | 10 / 10 / 0 |
| Scan execution coverage | 100% |
| Resources discovered | 10 |
| Governance and FinOps findings | 33 |
| Inventory duration | 6.834 seconds |

The selected scope is nine regional collector executions plus one account-wide S3 execution. Findings are review opportunities; they do not establish vulnerabilities or realized savings. Historical Phase 9 CLI results came from a different lab and are not a comparable performance baseline.

## S3 publication evidence

Inventory status SUCCESS; publication status COMPLETE. Exact object set and manifest references verified. All objects nonempty and encrypted using AES256; JSON and CSV content types verified.

| File | Bytes |
|---|---:|
| resource_inventory.json | 14,315 |
| resource_inventory.csv | 3,986 |
| governance_analysis.json | 35,770 |
| prioritized_findings.csv | 8,042 |
| finops_opportunities.csv | 169 |
| tag_compliance.csv | 1,852 |
| executive_summary.json | 18,521 |
| regional_analysis.json | 7,872 |
| regional_summary.csv | 980 |
| scan_coverage.json | 8,774 |
| scan_coverage.csv | 1,421 |
| _manifest.json | 797 |
| Total (11 reports + 1 manifest) | 102,499 |

The completion manifest is a publication convention, not an atomic transaction. Verification covers object metadata, manifest and report-set completeness, not detailed data reconciliation.

## CloudWatch operational evidence

| Metric | Observed |
|---|---:|
| Request-matched system events | START, END, REPORT |
| Lambda duration | 7,752.8 ms |
| Billed duration | 8,542 ms |
| Initialization | 788.88 ms |
| Configured memory | 512 MB |
| Maximum memory used | 130 MB |
| Memory utilization | 25.39% |
| Log retention | 30 days |
| Metric window status | CONSISTENT_WITH_SUCCESS |
| Invocation sum | 1 |
| Error sum | 0 |
| Throttle sum | 0 |
| Duration maximum | 7,752.8 ms |

All four metric queries returned one datapoint. Function/minute metrics are not request-specific. Retain the current memory and timeout until broader performance validation.

| Alarm | Threshold | Period | State at check | Actions enabled |
|---|---:|---:|---|---|
| Duration | 240,000 ms | 60 s | OK | No |
| Errors | 1 | 60 s | OK | No |
| Throttles | 1 | 60 s | OK | No |

No SNS notifications, EventBridge schedule, or custom partial-scan metric is deployed in this phase.

## Reproduction and evidence handling

Use the approved lab profile and independently supplied expected account ID. Review scripts before running. Run the verification scripts from the project root against the appropriate saved run; no new invocation is needed to verify an existing run.

```powershell
.\scripts\verify_deployment_security.ps1
.\scripts\verify_inventory_reports.ps1
.\scripts\verify_inventory_cloudwatch.ps1
```

`invoke_inventory_dev.ps1` creates a new manual invocation only after explicit approval. Raw metadata, reports and invocation evidence remain in ignored `build/` or report directories. Never publish actual account IDs, bucket names, ARNs tied to the account, state, saved plans, raw logs, or credentials. Preserve the original artifacts for private troubleshooting.

## Remaining limitations

One successful live execution does not establish production readiness, repeated-run reliability, complete inventory coverage across all services, or performance at scale. Detailed report content reconciliation, scheduler integration, collector-level tests, CI/CD, measured billing and final cleanup evidence remain future work. No automatic remediation is performed. The 76 Python tests passed at the Phase 11 post-merge checkpoint; Phase 12 publication requires a new regression run.
