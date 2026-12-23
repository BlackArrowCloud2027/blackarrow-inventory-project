<p align="center">
  <img src="assets/black-arrow-cloud.png" alt="Black Arrow Cloud — neon arrow and cloud emblem" width="100%" />
</p>

# Black Arrow | AWS Resource Inventory & FinOps Automation

![AWS](https://img.shields.io/badge/AWS-Resource%20Inventory-FF9900?logo=amazonwebservices&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Boto3](https://img.shields.io/badge/SDK-Boto3-FF9900)
![Terraform](https://img.shields.io/badge/IaC-Terraform%20(planned)-844FBA?logo=terraform&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/CI%2FCD-GitHub%20Actions%20(planned)-2088FF?logo=githubactions&logoColor=white)
![Status](https://img.shields.io/badge/Status-In%20Development-yellow)

## Overview

This project in the Black Arrow cloud engineering portfolio establishes a repeatable AWS resource inventory and FinOps analysis platform. It demonstrates Python automation, AWS API integration, resource governance, security assessment and cost visibility, with a locally validated Lambda execution path and S3 report publisher. Scheduled execution and infrastructure as code remain planned.

> **Project status (December 23, 2026):** Phases 1–9 are complete; Phase 9 was published to `main` in commit `0eaee2d`. Phase 10 (Lambda integration and S3 publication) is implemented and locally validated with 76 passing automated tests. Phase 10 feature branch publication and merge are pending. No Lambda infrastructure or live S3 report delivery has been deployed for this milestone. This is a personal lab, not a production-certified environment.

## Objectives

- Discover AWS resources using paginated boto3 API calls.
- Identify stopped EC2 instances and unattached EBS volumes for review.
- Evaluate encryption and required resource tags.
- Estimate recurring EBS storage charges using configurable regional rates.
- Discover EC2, EBS and RDS across selected AWS regions and collect account-wide S3 inventory once per run.
- Generate structured JSON and CSV reports.
- Reuse the inventory and reporting engine in a Lambda handler with validated S3 report publication.
- Deploy scheduled inventory automation using Lambda, EventBridge and Terraform.
- Maintain automated tests and extend validation to GitHub Actions.

## Architecture

### AWS — current implementation

```mermaid
flowchart TD
    A[Local Python Inventory Engine] --> B[Boto3 Session and STS identity]
    B --> O[Inventory orchestrator]
    O --> D[Enabled-region discovery and filtering]
    D --> C[EC2, EBS and RDS per selected region]
    O --> F[Account-wide S3 collector - once per run]
    C --> G[Consolidated resource inventory]
    F --> G
    C --> V[Scan status and coverage]
    F --> V
    G --> H[Centralized governance and FinOps analysis]
    V --> H
    H --> R[Regional analysis and reconciliation]
    R --> I[Console summary and exit status]
    R --> J[Reporting engine - schema v1.1]
    J --> K[Five JSON reports]
    J --> M[Six CSV reports]
```

The application uses the active AWS credential chain and a configurable primary region, defaulting to `us-east-1`. Regional collectors execute in each selected region, while S3 general-purpose bucket discovery runs once per account. Scan coverage distinguishes successful empty scans, partial failures and complete failures. Collectors perform read-only discovery; no automated remediation is performed.

### AWS — serverless application and target infrastructure

```mermaid
flowchart TD
    S["EventBridge schedule (planned)"] -. invokes .-> L
    subgraph APP["Lambda application — locally validated"]
        L["src.lambda_handler.lambda_handler"] --> O[Inventory orchestrator]
        O --> C[EC2, EBS and RDS by region]
        O --> B[Account-wide S3 discovery]
        C --> F[Governance, FinOps and regional analysis]
        B --> F
        F --> J["11 reports in isolated /tmp directory"]
        J --> P[S3 report publisher]
        P --> M[Completion manifest uploaded last]
        M --> R[Structured execution result]
    end
    P -. mocked upload .-> D["Private encrypted report bucket (planned)"]
    M -. mocked upload .-> D
    L -. logging .-> W["CloudWatch Logs (planned)"]
    T["Terraform (planned)"] -. provisions .-> S
    T -. provisions .-> D
    T -. provisions .-> W
    T -. provisions Lambda and IAM .-> L
```

The Lambda handler and publisher have passed local tests using mocked inventory and S3 API boundaries. The actual analysis and reporting engines run in those integration tests. The diagram shows the intended cloud architecture, not deployed resources.

### Technology mapping

| Capability | Technology | Status |
|---|---|---|
| Programming language | Python 3.13 | Implemented |
| AWS SDK | Boto3 / Botocore | Implemented |
| Compute inventory | Amazon EC2 | Implemented |
| Block storage inventory | Amazon EBS | Implemented |
| Database inventory | Amazon RDS | Implemented |
| Object storage inventory | Amazon S3 | Implemented |
| Resource tagging | Python tagging evaluation | Implemented |
| Storage cost estimation | Configurable EBS pricing | Implemented |
| Database governance | RDS configuration analysis | Implemented |
| Storage governance | S3 configuration analysis | Implemented |
| Application logging | Python logging | Implemented |
| Code quality | Ruff | Implemented |
| Centralized FinOps analysis | Python analysis engine | Implemented |
| Structured reporting | JSON and CSV files | Implemented |
| Multi-region discovery | Boto3 regional clients and region filtering | Implemented; live validated |
| Serverless execution | Python Lambda handler | Implemented; locally validated, deployment pending |
| Scheduled automation | Amazon EventBridge | Planned |
| Report publication | Boto3 S3 `PutObject` and completion manifest | Implemented; mocked API validation passed |
| Report storage | Private encrypted Amazon S3 bucket | Infrastructure planned |
| Infrastructure as code | Terraform | Planned |
| Identity and access | AWS IAM execution role | Planned |
| Monitoring | Amazon CloudWatch | Planned |
| Automated testing | Python unittest and simulated reporting validation | 76 discovered tests passed; further coverage planned |
| CI/CD automation | GitHub Actions | Planned |
| Version control | Git and GitHub | Implemented |

## Inventory scope and configuration

| Resource | Collected metadata and findings | Status |
|---|---|---|
| EC2 | Instance ID, type, state, IP addresses, VPC, subnet, launch time, tags; stopped instances | Implemented |
| EBS | Volume ID, type, capacity, IOPS, throughput, encryption, KMS key, snapshot, attachments, tags; unattached and gp2 volumes | Implemented |
| RDS | Engine, version, class, Multi-AZ, encryption, public access, backup retention | Implemented |
| S3 | Bucket metadata, encryption, public access, versioning and tags | Implemented |

The default mode scans the primary region only. Multi-region mode discovers account-enabled regions, then applies optional inclusion and exclusion lists. Exclusions take precedence. An unavailable requested region or empty selection raises a configuration error. S3 discovery remains account-wide in either mode.

| Environment variable | Default | Purpose |
|---|---|---|
| `AWS_DEFAULT_REGION` | `us-east-1` | Primary region for authentication and discovery |
| `MULTI_REGION_ENABLED` | `false` | Enable dynamic multi-region scanning |
| `AWS_INCLUDED_REGIONS` | Empty | Comma-separated allowlist; empty means all enabled regions in multi-region mode |
| `AWS_EXCLUDED_REGIONS` | Empty | Comma-separated exclusion list |
| `REPORT_DIRECTORY` | `reports` | Local report output directory |
| `REPORT_BUCKET` | Empty | Required destination bucket for Lambda publication; not required by local CLI |
| `REPORT_PREFIX` | `inventory` | S3 key prefix for timestamped report sets |
| `LAMBDA_REPORT_DIRECTORY` | `/tmp/blackarrow-reports` | Base directory for isolated temporary Lambda report files |

Configuration is loaded at Python startup. Set environment variables before launching the application.

Required tags: `Name`, `Environment`, `Owner`, `CostCenter`. Missing or blank values are reported as noncompliant.

## Repository structure

Proposed layout as implementation progresses:

```text
blackarrow-inventory-project/
├── assets/
│   └── black-arrow-cloud.png
├── .github/workflows/       # Planned CI/CD pipelines
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── main.py
│   ├── inventory.py
│   ├── lambda_handler.py
│   ├── collectors/
│   │   ├── __init__.py
│   │   ├── ec2.py
│   │   ├── ebs.py
│   │   ├── rds.py
│   │   └── s3.py
│   ├── analysis/
│   │   ├── __init__.py
│   │   ├── rules.py
│   │   ├── engine.py
│   │   ├── integration.py
│   │   └── regional.py
│   └── utils/
│       ├── __init__.py
│       ├── tagging.py
│       ├── pricing.py
│       ├── regions.py
│       ├── reporting.py
│       └── s3_publisher.py
├── terraform/
│   ├── modules/
│   └── environments/dev/
├── tests/
├── reports/                # Generated reports ignored; .gitkeep retained
│   └── .gitkeep
├── scripts/
│   ├── test_inventory.py
│   ├── test_lambda_handler.py
│   ├── test_main.py
│   ├── test_regional.py
│   ├── test_reporting.py   # Simulated validation
│   ├── test_reporting_v11.py
│   └── test_s3_publisher.py
├── diagrams/
├── docs/
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
└── README.md
```

## Prerequisites

- Authorized AWS lab account and credentials for read-only EC2, EBS, RDS and S3 discovery, including `ec2:DescribeRegions` for multi-region mode.
- Python 3.13, AWS CLI v2, Git and PowerShell.
- Visual Studio Code or another Python editor.
- Terraform CLI and GitHub Actions access for future deployment phases.
- MFA and billing alerts for the lab account.

## Deployment guide

### 1. Clone and authenticate

```powershell
git clone https://github.com/BlackArrowCloud2027/blackarrow-inventory-project.git
cd blackarrow-inventory-project
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
aws sts get-caller-identity
$env:AWS_DEFAULT_REGION = "us-east-1"
```

Configure AWS authentication using your approved credential method before running the inventory. Confirm the active account and region. Do not store access keys in the repository.

### 2. Execute local inventory

```powershell
python -m src.main
```

The application prints inventory and governance summaries for EC2, EBS, RDS and S3 and generates 11 local CSV and JSON reports when at least one collector succeeds and reporting completes.

### 3. Validate discovery

```powershell
aws ec2 describe-instances --region us-east-1 --query "Reservations[].Instances[].{ID:InstanceId,State:State.Name}" --output table
aws ec2 describe-volumes --region us-east-1 --query "Volumes[].{ID:VolumeId,Type:VolumeType,Size:Size,State:State,Encrypted:Encrypted}" --output table
python -m compileall src
python -m ruff check src
python -m ruff format --check src
```

Compare resource counts and findings against the AWS CLI. An empty inventory is valid when no resources exist in the selected region.

### 4. Execute multi-region inventory

```powershell
$env:AWS_DEFAULT_REGION = "us-east-1"
$env:MULTI_REGION_ENABLED = "true"
$env:AWS_INCLUDED_REGIONS = "us-east-1,us-east-2,us-west-2"
$env:AWS_EXCLUDED_REGIONS = ""
$env:REPORT_DIRECTORY = "reports"
aws ec2 describe-regions --all-regions --query "Regions[?OptInStatus=='opt-in-not-required' || OptInStatus=='opted-in'].RegionName" --output table
python -m src.main
$LASTEXITCODE
```

This example selects three regional scopes, for nine regional collector executions plus one account-wide S3 execution. Review coverage before interpreting the findings. S3 resources may appear in regions outside the selected regional scope; those regions are marked `NOT_SCANNED` for regional collectors.

| Exit code | Meaning |
|---:|---|
| 0 | Successful scan and report generation |
| 1 | Partial inventory; reports describe successfully collected resources only |
| 2 | Handled initialization, total collection, analysis or reporting failure |

Unexpected programming errors may propagate separately. A successful empty scan is not a failure. Complete collection failure does not produce governance reports.

### 5. Validate the serverless application locally

```powershell
python -m scripts.test_s3_publisher
python -m scripts.test_lambda_handler
python -m unittest discover -s scripts -p "test_*.py" -v
```

The targeted suites mock AWS calls and use temporary directories. They require no live report bucket or AWS infrastructure. Do not directly invoke the handler against a real account until the designated bucket and execution role have been provisioned and reviewed.

### 6. Deploy serverless infrastructure (planned)

Use Terraform to provision a Lambda function, least-privilege execution role, encrypted private S3 report bucket, CloudWatch logging and an EventBridge schedule. Validate manually before enabling scheduled execution. Deployment commands will be added when the Terraform roots are implemented.

| Proposed Lambda setting | Initial development value |
|---|---|
| Function name | `blackarrow-inventory-dev` |
| Runtime | Python 3.13 |
| Handler | `src.lambda_handler.lambda_handler` |
| Architecture | `x86_64` |
| Memory | 512 MB |
| Timeout | 300 seconds |
| Ephemeral storage | 512 MB |
| VPC attachment | None initially |
| CloudWatch log retention | 30 days |
| Schedule | Daily, enabled after manual validation |

These are proposed settings, not deployed configuration. Measure actual runtime, memory usage and API retry behavior before enabling recurring execution. Configure the report bucket and region allowlist through infrastructure configuration; use the execution role instead of embedded credentials.

### 7. Configure CI/CD (planned)

```mermaid
flowchart LR
    A[Pull request] --> B[Ruff and syntax checks]
    B --> C[Automated tests]
    C --> D[Terraform validation and plan]
    D --> E[Review and approval]
    E --> F[OIDC authentication and deployment]
    F --> G[Acceptance tests]
```

Use short-lived OIDC credentials, reviewed deployment plans and scoped IAM permissions. Pin action versions and never commit credentials, Terraform state, saved plans or live inventory reports.

## RDS inventory and database governance

The Amazon RDS inventory collector provides read-only discovery and configuration analysis of database instances across the selected AWS regions.

| Capability | Implementation |
|---|---|
| Database discovery | Paginated boto3 RDS API calls |
| Engine inventory | Database engine and version reporting |
| Compute inventory | Database instance class identification |
| Storage inventory | Allocated storage, storage type, IOPS and throughput |
| Encryption | Detection of unencrypted database storage |
| Public accessibility | Identification of publicly accessible databases |
| High availability | Standalone database Multi-AZ evaluation |
| Backup governance | Configurable minimum backup retention policy |
| Deletion protection | Detection of unprotected standalone databases |
| Resource governance | Required tag compliance |
| FinOps | Identification of stopped databases for review |

Cluster-managed databases are identified separately. Cluster-level availability, backup and deletion protection analysis is deferred to a future enhancement.

The collector does not modify or delete AWS resources. Findings represent configuration review opportunities rather than confirmed vulnerabilities or guaranteed cost savings.

## S3 inventory and storage governance

The Amazon S3 inventory collector provides account-wide discovery and configuration analysis of general-purpose S3 buckets. Bucket-specific configuration requests are directed to the discovered AWS region where available.

| Capability | Implementation |
|---|---|
| Bucket discovery | Paginated boto3 S3 API calls |
| Regional inventory | Bucket location identification |
| Encryption | Default encryption configuration evaluation |
| Public access | Bucket-level public access block evaluation |
| Bucket policy | Public policy status identification |
| Versioning | Enabled, suspended and disabled versioning identification |
| Lifecycle management | Lifecycle rule discovery and enabled rule counts |
| Access logging | Server access logging configuration evaluation |
| Resource governance | Required resource tag compliance |
| Error handling | Explicit identification of inaccessible configurations |
| FinOps | Storage lifecycle and governance review opportunities |

The collector operates using read-only AWS API permissions and does not retrieve, modify or delete bucket objects.

Missing lifecycle policies and other configuration findings represent review opportunities rather than confirmed cost savings or security vulnerabilities. Account-level public access settings, object ACLs and detailed storage utilization analysis are outside the current implementation scope.

## Centralized governance and FinOps analysis

The analysis engine (`src/analysis/engine.py`) consolidates resource findings using 20 explicit rules in `src/analysis/rules.py`, with fallback classifications for incomplete assessments and unrecognized findings. Severity ratings are project-specific, not official AWS ratings.

- Standardized finding IDs, severity ordering, categories and review recommendations.
- Required tag compliance and assessment coverage, with unknown results kept separate.
- Missing tag counts, ownership and cost-center grouping.
- Estimated EBS storage costs and monthly and annual savings opportunities for unattached volumes and gp2-to-gp3 migration.
- Unpriced volume and opportunity counts; removal and migration savings are not double-counted.

Estimates are storage-only and illustrative. No automated remediation is performed.

## Automated inventory and governance reporting

| Report | Purpose |
|---|---|
| `resource_inventory.json` | Complete resource inventory |
| `resource_inventory.csv` | Spreadsheet-compatible inventory |
| `governance_analysis.json` | Consolidated analysis |
| `prioritized_findings.csv` | Severity-based findings |
| `finops_opportunities.csv` | Estimated optimization opportunities |
| `tag_compliance.csv` | Resource tagging assessment |
| `executive_summary.json` | Versioned management summary |
| `regional_analysis.json` | Regional governance and FinOps analysis |
| `regional_summary.csv` | Regional metrics and coverage summary |
| `scan_coverage.json` | Collector execution status and coverage |
| `scan_coverage.csv` | Spreadsheet-compatible collector execution details |

All 11 reports use reporting schema v1.1 metadata as implemented. Reports are written to timestamped UTC directories under `reports/` by default. Local publication uses staging and cleanup to avoid publishing incomplete report sets. CSV output includes formula injection mitigation. Generated reports must remain excluded from Git because they can contain sensitive infrastructure metadata.

## Lambda execution and S3 report publication

`src/lambda_handler.py` reuses `run_inventory`, `analyze_inventory`, regional analysis and the existing reporting engine. It validates the destination bucket setting before discovery, preserves scan metadata, generates a report set in an invocation-specific temporary directory and calls `src/utils/s3_publisher.py`. Local temporary files are cleaned up on normal completion and handled exceptions; abrupt termination or timeout can leave temporary files behind.

The publisher validates the exact expected filenames, report count, file locations and nonempty contents before uploading. JSON and CSV content types are set explicitly. A timestamped UTC prefix separates successive report sets. A successful publication consists of **11 report objects plus one completion manifest**, for 12 S3 objects.

### Object layout

```text
s3://<designated-report-bucket>/inventory/<UTC-run-timestamp>/
    resource_inventory.json
    resource_inventory.csv
    governance_analysis.json
    prioritized_findings.csv
    finops_opportunities.csv
    tag_compliance.csv
    executive_summary.json
    regional_analysis.json
    regional_summary.csv
    scan_coverage.json
    scan_coverage.csv
    _manifest.json
```

The manifest is uploaded last and records `publication_status`, `inventory_status`, `report_count` and the object keys. Consumers should process only completed report sets with a valid manifest, and check the inventory status separately. `COMPLETE` describes publication, not necessarily complete AWS collection coverage.

### Execution behavior

| Condition | Report publication | Handler behavior |
|---|---|---|
| Successful collection | 11 reports and manifest | Returns `SUCCESS` |
| Partial collection | 11 reports and manifest with partial status | Returns `PARTIAL` and logs warning |
| Complete collection failure | None | Raises exception |
| Missing report bucket | None | Raises before inventory discovery |
| Authentication, analysis or report generation failure | None | Propagates exception |
| Report upload failure | Some objects may remain; completion manifest not intentionally uploaded | Propagates exception |
| Manifest upload failure | Report objects may remain | Propagates exception |

The structured result includes the request ID, schema version, scan status, selected regions, resource and finding totals, scan counts and coverage, inventory duration, published report count, destination bucket, run prefix and manifest key.

### Operational limitations and hardening

- AWS inventory and S3 writes are mocked in the Lambda tests; real IAM, bucket policy, encryption and Lambda runtime behavior remain unverified.
- Manifest-last publication is a completion convention, not an atomic multi-object transaction. An ambiguous network failure may occur after S3 accepts a write.
- Repeated invocations are isolated, but retry idempotency is not implemented. Retries can create additional report sets; incomplete prefixes and retention require an explicit lifecycle/cleanup design.
- Partial results are deliberately returned rather than raised; future monitoring must detect partial coverage separately from invocation errors.
- Restrict the reporting bucket and CloudWatch logs to authorized users. Reports can contain sensitive account and infrastructure metadata.

## Testing and validation

```powershell
python -m compileall src scripts
python -m ruff check src scripts
python -m ruff format --check src scripts
python -m scripts.test_reporting
python -m unittest discover -s scripts -p "test_*.py" -v
```

The standalone simulated reporting test passed with two synthetic resources, 11 reports, three findings, 50% tag compliance, 100% assessment coverage, $8 monthly and $96 annual potential savings. These values are synthetic, not actual billing data.

On December 23, 2026, Phase 10 local test discovery reported 76 passing tests:

| Test suite | Passed |
|---|---:|
| Inventory orchestration | 14/14 |
| Main application | 7/7 |
| Regional analysis | 16/16 |
| Enhanced reporting v1.1 | 17/17 |
| S3 report publisher | 11/11 |
| Lambda integration | 11/11 |
| **Total** | **76/76** |

Compilation, Ruff linting and formatting (28 files) also passed. Tests cover simulated access denial, throttling, endpoint failures, partial and empty scans, regional reconciliation, formula injection mitigation and report publication cleanup.

Phase 10 adds report-set validation, content types, manifest ordering and contents, partial inventory publication, error propagation, missing destination configuration, invocation isolation and temporary directory cleanup. The Lambda integration suite uses synthetic inventories, executes the actual analysis, reporting and publisher logic, and captures mocked S3 uploads. It does not establish live AWS delivery or actual Lambda performance. Additional collector-level API tests, populated Lambda integration fixtures and CI/CD integration remain planned.

## Security baseline

| Control | Current or target behavior |
|---|---|
| Identity | Read-only discovery; dedicated least-privilege Lambda role planned |
| Encryption | Detect unencrypted EBS and RDS storage and evaluate S3 encryption; private encrypted report bucket planned |
| Governance | Evaluate required tags and report findings |
| Remediation | No automatic resource deletion or modification |
| Data protection | Keep live inventory and credentials out of Git; invocation-specific temporary file cleanup tested |
| Report delivery | Manifest-last publication validated with mocks; real bucket access controls pending |
| Monitoring | Local application logging; CloudWatch planned |
| CI/CD | OIDC and automated validation planned |

## Required IAM permissions

The inventory collectors require read-only AWS API permissions to discover resources and evaluate their configuration. Serverless report delivery adds a separate, narrowly scoped write permission for the designated report destination.

### EC2 and EBS

| IAM permission | Purpose |
|---|---|
| `ec2:DescribeInstances` | Discover EC2 instances and configuration |
| `ec2:DescribeVolumes` | Discover EBS volumes and storage configuration |
| `ec2:DescribeRegions` | Discover account-enabled AWS regions in multi-region mode |

### Amazon RDS

| IAM permission | Purpose |
|---|---|
| `rds:DescribeDBInstances` | Discover RDS database instances |
| `rds:ListTagsForResource` | Retrieve database resource tags |

### Amazon S3

| IAM permission | Purpose |
|---|---|
| `s3:ListAllMyBuckets` | Discover account-owned general-purpose buckets |
| `s3:GetBucketLocation` | Identify bucket regions |
| `s3:GetBucketTagging` | Retrieve bucket resource tags |
| `s3:GetEncryptionConfiguration` | Evaluate default encryption configuration |
| `s3:GetBucketPublicAccessBlock` | Evaluate bucket-level public access controls |
| `s3:GetBucketPolicyStatus` | Identify policies classified as public |
| `s3:GetBucketVersioning` | Evaluate bucket versioning |
| `s3:GetLifecycleConfiguration` | Discover lifecycle rules |
| `s3:GetBucketLogging` | Evaluate server access logging |

### Least-privilege access

The inventory collectors do not require permissions to create, modify or delete inventoried AWS resources.

The S3 collector does not require access to bucket objects and does not use the following permissions:

- `s3:GetObject`
- `s3:PutObject`
- `s3:DeleteObject`

A dedicated least-privilege Lambda execution role will be provisioned using Terraform during the infrastructure implementation phase. The S3 publisher (separate from the S3 discovery collector) will require:

| Permission | Intended scope |
|---|---|
| `s3:PutObject` | Designated report bucket and configured object prefix, including the completion manifest |
| `logs:CreateLogStream`, `logs:PutLogEvents` | Designated Lambda log group and streams |
| KMS permissions, if using SSE-KMS | Only the selected reporting key and required operations |

Provision the log group with Terraform or allow log group creation where needed. The publisher does not need object read, delete or bucket administration privileges. Enforce the bucket encryption configuration and public access blocking through infrastructure, and validate the resulting effective permissions before deployment.

Access-denied S3 configuration responses are recorded as incomplete evaluations rather than confirmed compliance failures.

The application also calls STS GetCallerIdentity, which does not require an explicit allow. Future collectors and report delivery will require additional narrowly scoped permissions.

## Acceptance criteria

### Resource discovery

- [x] AWS authentication and account identity verified.
- [x] EC2 instance inventory collector implemented.
- [x] EBS volume inventory collector implemented.
- [x] RDS database instance inventory collector implemented.
- [x] S3 general-purpose bucket inventory collector implemented.
- [x] Paginated AWS resource discovery implemented.
- [x] Combined resource inventory generated.
- [x] Resource discovery compared against AWS CLI results.
- [x] Multi-region resource discovery validated.
- [x] Account-wide S3 discovery executed without regional duplication.

### Security and governance

- [x] Required resource tagging evaluation implemented.
- [x] Unencrypted EBS volume detection implemented.
- [x] RDS storage encryption evaluation implemented.
- [x] RDS public accessibility evaluation implemented.
- [x] Standalone RDS Multi-AZ configuration evaluation implemented.
- [x] Standalone RDS backup retention evaluation implemented.
- [x] Standalone RDS deletion protection evaluation implemented.
- [x] S3 default encryption configuration evaluation implemented.
- [x] S3 bucket-level public access block evaluation implemented.
- [x] S3 public bucket policy status evaluation implemented.
- [x] S3 versioning evaluation implemented.
- [x] S3 lifecycle configuration evaluation implemented.
- [x] S3 server access logging evaluation implemented.
- [x] S3 access-denied configuration handling implemented.
- [x] Unknown tag compliance distinguished from noncompliance.
- [ ] Dedicated least-privilege Lambda execution role deployed and validated.
- [x] Centralized tag compliance and assessment coverage calculated.

### FinOps and cost optimization

- [x] Stopped EC2 instance identification implemented.
- [x] Unattached EBS volume identification implemented.
- [x] EBS gp2 to gp3 migration review implemented.
- [x] Estimated monthly EBS storage cost calculation implemented.
- [x] Estimated annual unattached EBS storage cost calculation implemented.
- [x] Stopped RDS instance identification implemented.
- [x] S3 lifecycle governance review implemented.
- [x] Centralized FinOps analysis implemented.
- [x] Finding severity classifications implemented.
- [x] Resource ownership and cost-center summaries generated.
- [x] Prioritized cost optimization recommendations generated.

### Automation and reporting

- [x] JSON report generation implemented.
- [x] CSV report generation implemented.
- [x] Executive summary reporting implemented.
- [x] Regional analysis and scan coverage reports implemented.
- [x] All 11 reports generated and validated locally.
- [x] AWS Lambda handler implemented and locally validated.
- [x] S3 report publisher and completion manifest implemented and tested using mocks.
- [x] Partial execution, failure propagation and temporary directory cleanup tested.
- [ ] Terraform infrastructure deployed.
- [ ] Encrypted S3 report storage configured.
- [ ] EventBridge scheduled execution configured.
- [ ] CloudWatch execution monitoring validated.

### Testing and CI/CD

- [x] Python compilation validation completed.
- [x] Ruff code quality validation completed.
- [x] Simulated reporting validation confirmed.
- [x] Automated unit tests implemented.
- [ ] Expand mocked AWS API tests at the individual collector level.
- [ ] GitHub Actions validation pipeline implemented.
- [x] Local Lambda integration and mocked S3 publication validated.
- [ ] End-to-end live AWS Lambda execution and report delivery validated.
- [ ] Final architecture documentation completed.
- [ ] Actual deployment costs and cleanup results documented.

## Cost management

The current local collector and mocked serverless tests do not provision AWS infrastructure. Future deployment adds Lambda execution, S3 storage and requests, CloudWatch logging and potentially KMS and scheduling costs; measure these during live validation. Existing resources continue to incur their normal charges; API requests may also incur charges where applicable. EBS estimates use configurable illustrative `us-east-1` storage rates, not live billing data. Other regions and unconfigured volume types are reported as unpriced. The example rates below are illustrative; verify active rates in `src/config.py` before relying on estimates.

| Example volume type | Assumed USD per GB-month |
|---|---:|
| gp3 | 0.080 |
| gp2 | 0.100 |
| io1 / io2 | 0.125 |
| st1 | 0.045 |
| sc1 | 0.015 |
| standard | 0.050 |

A 100 GB gp3 volume is estimated at $8 per month under these assumptions. Additional IOPS, throughput, snapshots, requests and other charges are excluded. Unpriced volumes return `None`; summary totals exclude them. Annual unattached storage estimates assume unchanged capacity and rates for twelve months.

Unattached volumes and gp2 volumes are review opportunities, not guaranteed savings. Confirm dependencies, retention requirements and performance needs before making changes. Use [AWS EBS Pricing](https://aws.amazon.com/ebs/pricing/) and the [AWS Pricing Calculator](https://calculator.aws/) before provisioning future infrastructure.

## Cleanup

Local inventory execution and mocked Lambda tests require no cloud resource cleanup. Do not delete inventoried resources as part of project cleanup. Remove generated local reports securely when no longer needed. The handler cleans invocation-specific temporary files during normal and exceptional exits; review storage after abnormal termination.

After serverless deployment is implemented, disable the schedule and review a Terraform destruction plan for project-owned resources only. Preserve required reports and state until dependent infrastructure is removed. Verify billing after cleanup.

## Implementation roadmap

- [x] Phase 1 — Local development environment
- [x] Phase 2 — Project directory structure
- [x] Phase 3 — EC2 inventory collector
- [x] Phase 4 — EBS inventory collector
- [x] Phase 5 — RDS inventory collector
- [x] Phase 6 — S3 inventory collector
- [x] Phase 7 — Centralized FinOps and tagging analysis
- [x] Phase 8 — CSV and JSON reporting
- [x] Phase 9 — Multi-region inventory
- [x] Phase 10 — AWS Lambda handler and S3 publisher (locally validated; merge pending)
- [ ] Phase 11 — Terraform infrastructure
- [ ] Phase 12 — AWS deployment
- [ ] Phase 13 — EventBridge scheduled automation
- [ ] Phase 14 — Expand automated unit testing and collector-level coverage
- [ ] Phase 15 — GitHub Actions CI/CD pipeline
- [ ] Phase 16 — Deployment validation
- [ ] Phase 17 — Final architecture documentation and portfolio evidence

Future enhancements: multi-account inventory, AWS Organizations integration, AWS Cost Explorer integration, AWS Pricing API integration, RDS cluster-level governance, S3 Storage Lens integration, automated notifications and centralized FinOps dashboards.

## Implementation progress

Development milestone: **10 of 17 phases implemented and locally validated (58.8%, rounded to 59%)**. Phase 9 is published on `main`; Phase 10 feature branch review, publication and merge are pending. This measures development phases, not production readiness.

![Implementation Progress](https://img.shields.io/badge/Implementation%20Progress-59%25-FF1A1A?style=for-the-badge)
![Collectors](https://img.shields.io/badge/Collectors-4%20of%204-success?style=for-the-badge)
![Automated Tests](https://img.shields.io/badge/Tests-76%2F76-success?style=for-the-badge)
![Scan Coverage](https://img.shields.io/badge/Phase%209%20Scan%20Coverage-100%25-success?style=for-the-badge)
![Reporting](https://img.shields.io/badge/Reports-11-blue?style=for-the-badge)
![Schema](https://img.shields.io/badge/Schema-v1.1-blue?style=for-the-badge)
![Deployment](https://img.shields.io/badge/Deployment-Pending-yellow?style=for-the-badge)

### Live multi-region validation — December 23, 2026

The following aggregated results were observed in a local live AWS execution. No raw inventory files or AWS account identifiers are included here.

| Validation metric | Observed result |
|---|---:|
| Enabled regions discovered | 17 |
| Selected regional scan scope | 3 |
| Collector executions | 10 |
| Successful collector executions | 10 |
| Scan execution coverage (selected scope) | 100% |
| Resources discovered | 42 |
| RDS instances | 1 |
| S3 buckets | 41 |
| Governance and FinOps findings | 155 |
| Reports generated | 11 |
| Automated tests passed | 54/54 |
| Inventory orchestration duration | 51.079 seconds |
| Application exit code | 0 |

Account-wide S3 discovery returned resources outside the selected regional scope, and eight successful empty scans were distinguished from failures. The 100% scan execution coverage applies to the selected regional collectors and account-wide S3 execution, not every AWS service or enabled region. The live environment had no discovered EC2 instances or EBS volumes in the selected regions; nonempty EC2/EBS discovery is not established by this particular run. Findings are configuration review opportunities, not evidence of compromise. EBS-only estimates do not represent total AWS spending.

| Component | Status |
|---|---|
| EC2, EBS, RDS and S3 collectors | Implemented |
| Centralized governance and FinOps | Implemented and validated |
| Structured reporting | 11 reports; simulated and live validation passed |
| Multi-region orchestration | Live validated across three selected regions |
| Lambda handler and S3 report publisher | Implemented and locally validated; live deployment pending |
| Terraform, IAM, EventBridge and CloudWatch | Planned |
| Automated testing | 76 tests passed; further coverage planned |
| GitHub Actions CI/CD | Planned |

### Local serverless validation — December 23, 2026

| Validation metric | Result |
|---|---:|
| Phase 9 regression tests | 54/54 |
| S3 publisher tests | 11/11 |
| Lambda integration tests | 11/11 |
| Total discovered automated tests | 76/76 |
| Report objects per completed mocked publication | 11 |
| Completion manifest objects | 1 |
| Simulated partial scan coverage | 90% |
| Python files passing format check | 28 |
| Remaining Ruff violations | 0 |
| Live Lambda deployment | Pending |

The successful Lambda integration tests demonstrate local application behavior at mocked AWS boundaries. The earlier live inventory results describe the CLI execution, not a deployed Lambda.

### Next milestone

Phase 11 — Terraform infrastructure development, following Phase 10 feature branch review and merge. Prepare a reproducible deployment package, a dedicated execution role, a private encrypted report bucket, Lambda configuration and CloudWatch log retention. Keep the schedule disabled or undeployed until manual live validation. The Phase 9 S3 collector took approximately 42 seconds, so Lambda timeout and performance testing will be important. Live deployment, retry hardening, retention, scheduling and monitoring remain future work.

**Last updated:** December 23, 2026.

## References

- [Boto3 documentation](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)
- [Amazon EC2 documentation](https://docs.aws.amazon.com/ec2/)
- [Amazon EBS documentation](https://docs.aws.amazon.com/ebs/)
- [AWS Lambda](https://docs.aws.amazon.com/lambda/)
- [Amazon EventBridge](https://docs.aws.amazon.com/eventbridge/)
- [Terraform AWS provider](https://registry.terraform.io/providers/hashicorp/aws/latest/docs)
- [GitHub Actions OIDC](https://docs.github.com/en/actions/security-for-github-actions/security-hardening-your-deployments/about-security-hardening-with-openid-connect)

## Author

**Eric P. Francis** — Black Arrow Cloud Engineering Portfolio

[LinkedIn](https://www.linkedin.com/in/eric-p-francis/)
