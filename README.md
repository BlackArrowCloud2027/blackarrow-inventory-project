<p align="center">
  <img src="assets/gridhacker-ai-banner.png" alt="Black Arrow GRIDHACKER AI — neon cyber-grid concept banner" width="100%" />
</p>

# BLACK ARROW | GRIDHACKER AI

### AWS Cloud Intelligence & Governance Platform

**DISCOVER // ANALYZE // SECURE // AUTOMATE**

*Every resource has a signature. Every configuration leaves a trace. Make nothing invisible on the Grid.*

![AWS](https://img.shields.io/badge/AWS-Resource%20Inventory-FF9900?logo=amazonwebservices&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![Boto3](https://img.shields.io/badge/SDK-Boto3-FF9900)
![Terraform](https://img.shields.io/badge/IaC-Terraform%20deployed-844FBA?logo=terraform&logoColor=white)
![GitHub Actions](https://img.shields.io/badge/CI%2FCD-Integrated%20CI%20%7C%20CD%20in%20progress-2088FF?logo=githubactions&logoColor=white)
![Amazon Bedrock](https://img.shields.io/badge/AI-Amazon%20Bedrock%20planned-7454C8)
![Tests](https://img.shields.io/badge/Tests-229%2F229-success)
![Coverage](https://img.shields.io/badge/Combined%20Coverage-96.08%25-success)
![Status](https://img.shields.io/badge/Status-Active%20development-yellow)

> **Concept branding:** GRIDHACKER AI is the proposed evolution of the existing Black Arrow AWS Resource Inventory & FinOps Automation project. The banner illustrates the target product identity, not a claim that AI is deployed. This independent portfolio project is not affiliated with any film franchise or endorsed by AWS or GitHub.

## Status at a glance

**82.4% original roadmap complete | 229 tests passed | 96.08% combined code coverage**

| Component | Last verified status |
|---|---|
| Core cloud inventory and reporting | 🟢 Deployed and live validated in a personal AWS lab |
| Deterministic governance and FinOps | 🟢 Implemented and validated |
| EventBridge scheduling | 🟢 Controlled one-time execution passed; recurring schedule disabled |
| GitHub continuous integration | 🟢 Python, Terraform static validation and Lambda packaging passing |
| AWS OIDC authentication | 🟢 Both plan and apply roles authenticated; manual apply-environment approval tested |
| Controlled Terraform planning and deployment | 🟢 Controlled planning and tested isolation validated; deployment approval design next; no CI apply |
| GRIDHACKER AI intelligence engine | 🔵 Concept / planned; no model invocation or AI deployment |
| Production or commercial release | ⚪ Pending |

| Engineering metric | Last verified result |
|---|---:|
| Original roadmap phases completed and published | 14 / 17 (82.4%) |
| Phase 15 milestones completed | 11 / 14 (78.6%) after this documentation is merged |
| Phase 15.11 checkpoints completed | 7 / 7 after publication |
| Automated tests | 229 / 229 |
| Statement / branch / combined coverage | 97.20% / 91.80% / 96.08% |
| Collector statement and branch coverage | 100% each (four collectors) |
| Coverage quality gates | 11 / 11 |
| Terraform managed resources | 35 (6 bootstrap + 26 application + 3 OIDC) |
| Required GitHub status checks | 10 |
| Regional scope of validated scans | 3 selected regions |
| Reports per completed publication | 11 + completion manifest |
| Last verified Terraform drift | No changes in the respective observed plans |

These are project milestones and previously observed results, not live telemetry or a measure of production readiness. Status reflects the December 29, 2026 engineering checkpoint (December 30 UTC); Phase 15.11 closes on publication of the acceptance record. The original 17-phase roadmap remains the basis of the 82.4% figure; proposed AI phases are tracked separately.

## Overview

GRIDHACKER AI is the planned AI-enhanced evolution of Black Arrow's repeatable AWS resource inventory and FinOps analysis platform. The existing application demonstrates Python automation, AWS API integration, resource governance, security configuration assessment and cost visibility. It includes deployed Lambda execution, encrypted S3 report publication, EventBridge Scheduler, separate delivery and execution failure queues, CloudWatch monitoring and scoped IAM roles. A manual Lambda invocation and a controlled one-time scheduled invocation have passed observed execution and publication checks.

The continuous integration foundation now runs in GitHub Actions. Separate AWS OIDC roles and environment-based approval controls have been validated; controlled Terraform planning and selected permission boundaries are validated; controlled deployment remains in development. The permanent daily schedule remains disabled. The application does not automatically remediate discovered resources.

The future intelligence layer is intended to explain verified findings, support cloud inventory questions and help engineers interpret proposed infrastructure changes. No generative AI functionality has been implemented or deployed. This is an advanced functional prototype in an authorized personal development laboratory, not a production-certified or commercially released service.

**Mission:** visibility without compromise; intelligence grounded in evidence; security by design; automation with accountability; least-privilege access; and human-controlled infrastructure changes.

## Objectives

- Discover AWS resources using paginated boto3 API calls.
- Identify stopped EC2 instances and unattached EBS volumes for review.
- Evaluate encryption and required resource tags.
- Estimate recurring EBS storage charges using configurable regional rates.
- Discover EC2, EBS and RDS across selected AWS regions and collect account-wide S3 inventory once per run.
- Generate structured JSON and CSV reports.
- Reuse the inventory and reporting engine in a Lambda handler with validated S3 report publication.
- Deploy scheduled inventory automation using Lambda, EventBridge and Terraform.
- Maintain automated tests, coverage gates and GitHub Actions CI; finish controlled Terraform planning and deployment.
- Explore an advisory AI intelligence layer after completion of the original roadmap.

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

### AWS — deployed serverless application

```mermaid
flowchart TD
    S["EventBridge Scheduler — daily disabled"] --> E["Scoped Scheduler execution role"]
    E -- asynchronous invocation --> L
    S -. delivery failure .-> Q1["SQS Scheduler DLQ — SSE-SQS"]
    L -. asynchronous execution failure .-> Q2["SQS Lambda failure destination — SSE-SQS"]
    subgraph APP["Lambda application — live validated"]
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
    P --> D["Private encrypted report bucket (deployed)"]
    M --> D
    L --> W["CloudWatch Logs and alarms"]
    BOOT["Terraform bootstrap (deployed)"] --> STATE["S3 remote state"]
    T["Terraform application root (deployed)"] --> STATE
    T --> D
    T --> W
    T -- provisions Lambda and IAM --> L
    T --> S
    T --> E
    T --> Q1
    T --> Q2
```

The Lambda handler and publisher have passed local tests using mocked inventory and S3 API boundaries. The actual analysis and reporting engines run in those integration tests. Both application infrastructure and remote-state bootstrap are deployed. A manual invocation and a controlled one-time EventBridge Scheduler invocation have been verified. Scheduler delivery failures and Lambda asynchronous execution failures have separate SQS destinations; deliberate failure delivery testing remains pending.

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
| Serverless execution | Python Lambda handler | Deployed; first live execution verified |
| Scheduled automation | Amazon EventBridge Scheduler | Deployed; one-time execution verified; daily schedule disabled |
| Failure handling | Amazon SQS and Lambda asynchronous destinations | Deployed; configuration verified; deliberate failure delivery not tested |
| Report publication | Boto3 S3 `PutObject` and completion manifest | Implemented; mocked tests and live publication verified |
| Report storage | Private encrypted Amazon S3 bucket | Deployed; security and object encryption verified |
| Infrastructure as code | Terraform | Deployed; saved post-deployment plan reports no changes |
| Identity and access | Scoped Lambda and Scheduler IAM execution roles | Deployed; policy configuration and selected Lambda simulations verified |
| Monitoring | Amazon CloudWatch | Log delivery, 30-day retention and three alarm configurations verified |
| Automated testing | Python unittest, mocks and Botocore Stubber | 229 discovered tests passed; all four collectors fully covered |
| Coverage enforcement | Coverage.py and `scripts/check_coverage.py` | 11/11 local quality gates passed |
| Continuous integration | GitHub Actions | Python, Terraform static checks and Lambda packaging validated |
| Cloud identity for CI/CD | GitHub OIDC and AWS STS | Both authentication roles validated; restricted planning policy deployed and tested |
| Controlled deployment | Terraform and GitHub environments | In development; no CI apply enabled |
| Generative AI | Amazon Bedrock (proposed) | Concept only; not implemented |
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

Repository layout, including Phase 13 scheduling, Phase 14 tests, Phase 15 CI and the new branding asset supplied with this documentation update:

```text
blackarrow-inventory-project/
├── assets/
│   ├── black-arrow-cloud.png
│   └── gridhacker-ai-banner.png  # Concept branding
├── .github/workflows/
│   ├── python-ci.yml
│   ├── terraform-ci.yml
│   ├── lambda-package.yml
│   ├── aws-oidc-validation.yml
│   └── terraform-plan.yml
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
│   ├── README.md           # Infrastructure and scheduling documentation
│   ├── bootstrap/         # Separate local-state root
│   ├── github-oidc/       # Separate OIDC administration state
│   ├── modules/
│   │   ├── iam/
│   │   ├── lambda/
│   │   ├── monitoring/
│   │   ├── report-storage/
│   │   └── scheduler/
│   └── environments/dev/  # S3 remote-state root
├── tests/
├── reports/                # Generated reports ignored; .gitkeep retained
│   └── .gitkeep
├── scripts/
│   ├── build_lambda.ps1
│   ├── invoke_inventory_dev.ps1
│   ├── verify_deployment_security.ps1
│   ├── verify_inventory_cloudwatch.ps1
│   ├── verify_inventory_reports.ps1
│   ├── verify_inventory_scheduler.ps1
│   ├── start_inventory_scheduler_test.ps1
│   ├── verify_inventory_scheduler_execution.ps1
│   ├── diagnose_inventory_scheduler_execution.ps1
│   ├── check_coverage.py
│   ├── test_ec2_collector.py
│   ├── test_ebs_collector.py
│   ├── test_rds_collector.py
│   ├── test_s3_collector.py
│   ├── test_region_discovery.py
│   ├── test_governance_rules.py
│   ├── test_finops_engine.py
│   ├── test_inventory.py
│   ├── test_lambda_handler.py
│   ├── test_main.py
│   ├── test_regional.py
│   ├── test_reporting.py   # Simulated validation
│   ├── test_reporting_v11.py
│   └── test_s3_publisher.py
├── diagrams/
├── docs/
│   ├── phase12-deployment-validation.md
│   ├── phase13-eventbridge-scheduling.md
│   ├── phase14-testing-validation.md
│   └── phase15-11-plan-security-acceptance.md
├── requirements.txt
├── requirements-dev.txt
├── requirements-lambda.txt
├── build/                 # Generated deployment, coverage and invocation evidence; ignored
├── .gitignore
└── README.md
```

## Prerequisites

- Authorized AWS lab account and credentials for read-only EC2, EBS, RDS and S3 discovery, including `ec2:DescribeRegions` for multi-region mode.
- Python 3.13, AWS CLI v2, Git and PowerShell.
- Visual Studio Code or another Python editor.
- Terraform CLI (validated with 1.17.3 and AWS provider 6.75.0); GitHub Actions access for CI and authorized future deployment workflows.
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

### 6. Prepare and verify serverless infrastructure

The bootstrap and development Terraform roots are separate. Both bootstrap and the development application have been deployed, including the Phase 13 Scheduler module. Recurring execution remains disabled.

For a new deployment or an intentional application code update, activate the Python 3.13 virtual environment from the repository root and build the deployment package. For drift verification of the existing deployment, retain the existing ZIP; rebuilding may change its hash:

```powershell
.\scripts\build_lambda.ps1
```

Configure an authorized AWS lab profile and independently enter the expected account ID. Copy the backend configuration example to `terraform/environments/dev/backend.local.tfbackend` and fill in the existing bootstrap bucket and allowed account ID locally. Do not commit this file or create a second bootstrap bucket when one already exists.

From the repository root, run the following block after configuring the correct profile:

```powershell
& {
    $env:AWS_PROFILE = Read-Host "Authorized AWS lab profile"
    $env:TF_VAR_expected_account_id = Read-Host "Expected AWS lab account ID"

    if ($env:TF_VAR_expected_account_id -notmatch '^\d{12}$') {
        throw "Invalid expected account ID."
    }

    $active = aws sts get-caller-identity --query Account --output text
    if ($LASTEXITCODE -ne 0 -or $active -ne $env:TF_VAR_expected_account_id) {
        throw "AWS account verification failed."
    }

    Push-Location terraform/environments/dev
    try {
        terraform init "-backend-config=backend.local.tfbackend"
        if ($LASTEXITCODE -ne 0) { throw "Initialization failed." }

        terraform validate
        if ($LASTEXITCODE -ne 0) { throw "Validation failed." }

        terraform plan "-out=dev.tfplan" "-var=scheduler_enabled=false" "-input=false" "-lock-timeout=60s"
        if ($LASTEXITCODE -ne 0) { throw "Planning failed." }
    }
    finally {
        Pop-Location
    }
}
```

Use a credential session without conflicting environment access keys. The provider and backend restrict access to the intended account. Review the complete plan locally; do not publish raw plan files, JSON plans or state. The initial deployment has been completed; any future apply requires a fresh, reviewed plan and explicit authorization.

See [Terraform infrastructure documentation](terraform/README.md) for the module design and configuration details.

| Lambda setting | Deployed development value |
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
| Schedule | EventBridge Scheduler deployed; daily 6:00 AM America/Chicago, disabled |

The application is deployed and both manual and controlled scheduled invocations have passed operational verification. Evaluate performance across larger inventories and repeated executions before tuning or enabling recurring execution. Configure the report bucket and region allowlist through infrastructure configuration; use the execution role instead of embedded credentials.

### 7. Verify an existing deployment

Restore the authorized `blackarrow-lab` profile and independently verified expected account ID before running these scripts. Use the same approved account and default workspace as the deployment.

```powershell
.\scripts\verify_deployment_security.ps1
.\scripts\verify_inventory_reports.ps1
.\scripts\verify_inventory_cloudwatch.ps1
.\scripts\verify_inventory_scheduler.ps1
```

Report and CloudWatch checks use a saved invocation under ignored `build/invocations/`. Select the appropriate run explicitly if multiple runs exist. `invoke_inventory_dev.ps1` performs a new, explicitly authorized invocation and is not required for verification of a previous run. Do not publish raw responses, reports or logs. See [Phase 12 deployment validation](docs/phase12-deployment-validation.md).

### 8. Verify scheduled inventory automation

With the authorized lab session active, the read-only Scheduler verifier checks the disabled daily schedule, scoped IAM policies, encrypted queues, retry configuration and deployed Lambda package identity.

```powershell
.\scripts\verify_inventory_scheduler.ps1
```

Only when explicitly authorized to create a new integration test, execute the following utility once. It creates a temporary one-time schedule configured for automatic deletion without modifying the permanent daily schedule.

```powershell
.\scripts\start_inventory_scheduler_test.ps1
```

Use the evidence filename returned by the utility to verify the existing test after its scheduled execution and telemetry observation delay. Replace the placeholder with the local evidence path; do not rerun the creation utility merely because telemetry is delayed.

```powershell
.\scripts\verify_inventory_scheduler_execution.ps1 -EvidenceFile "build/invocations/<test-evidence-file>.json"
```

If verification is incomplete, the read-only diagnostic utility can inspect the same evidence file. Do not create duplicate tests or manually invoke Lambda in the observation window.

```powershell
.\scripts\diagnose_inventory_scheduler_execution.ps1 -EvidenceFile "build/invocations/<test-evidence-file>.json"
```

The verifier correlates the isolated observation window with Lambda system logs, application completion, published coverage reports, exact manifest references, object metadata, aggregate metrics and approximate failure queue counts. See [Phase 13 scheduling documentation](docs/phase13-eventbridge-scheduling.md) for the sanitized results and limitations.

### 9. Secure CI/CD — Phase 15 (in progress)

```mermaid
flowchart TD
    PR[Pull request or feature push] --> PY[Python lint, tests and coverage gates]
    PR --> TF[Terraform format and static validation]
    PR --> ZIP[Lambda ZIP build and integrity checks]
    PY --> G[Protected main branch]
    TF --> G
    ZIP --> G
    G --> O[Manual OIDC validation]
    O --> P[dev-plan environment: authentication verified]
    O --> A[dev-apply environment: manual approval and authentication verified]
    P --> PLAN[Restricted Terraform plan and isolation checks]
    PLAN -. planned .-> REVIEW[Review immutable plan and artifact]
    REVIEW -. planned .-> APPLY[Explicitly approved Terraform apply]
    APPLY -. planned .-> ACCEPT[Acceptance tests]
```

Solid paths depict implemented validation; dotted paths are proposed deployment stages, not enabled workflows.

| Workflow | Verified scope |
|---|---|
| `python-ci.yml` | Dependency integrity, Ruff, compilation, 229 tests, 11 coverage gates, coverage evidence |
| `terraform-ci.yml` | Format, backend-disabled initialization and validation of three roots and five modules; readonly root lockfiles; no cloud authentication |
| `lambda-package.yml` | Linux CI ZIP build targeting Python 3.13/x86_64, seven pinned dependencies, archive checks, isolated imports and SHA-256 manifest |
| `aws-oidc-validation.yml` | Manual main-branch environment dispatch, short-lived credentials, account/session checks and selected negative authorization tests |
| `terraform-plan.yml` | Manual protected-main baseline; verified deployed ZIP; locked plan; opt-in live isolation; sanitized results only |

The protected `main` branch requires pull requests and ten GitHub Actions status checks. Both `dev-plan` and `dev-apply` environments are restricted to `main`; the apply environment requires manual reviewer approval. The solo-project approval gate permits self-review and is not independent separation of duties. OIDC roles use exact environment-specific trust subjects and short-lived sessions. The planning role now has one scoped inline policy; the apply role remains authentication-only. Neither role has attached managed policies at the last verified policy deployment. Both authentication workflows passed; nine live planning-role isolation checks and 13 deployed-role policy simulations passed. These do not establish exhaustive permission isolation.

The OIDC administration root uses a separate remote-state key, `security/github-oidc/terraform.tfstate`. Keep this root under authorized human administration. The deployed planning policy explicitly denies administrative state access and application state overwrite/deletion while permitting development state read and lockfile management. State key separation alone is not an access-control boundary. No CI apply permissions were added.

CI builds are validated artifacts, not deployed packages. The CI ZIP hash differs from the existing deployed package; no reproducible byte-for-byte build guarantee is claimed. Review package identity before live planning. Never publish credentials, raw Terraform state, saved plans, JSON plans, live inventory data or sensitive logs in this public repository. Apply requires an explicitly authorized, reviewed plan tied to its approved source and artifact.

#### Last verified CI/CD evidence — December 29, 2026

| Evidence | Result |
|---|---|
| Phase 14 publication | Merged to `main` (`776b24a`) |
| CI foundation, OIDC root, validation workflow | Seven protected PRs merged (including initial CI foundation) |
| Latest verified main Python / Terraform / Lambda CI | Success |
| Terraform static validation targets | 8 (3 roots, 5 modules) |
| OIDC IAM root initial deployment | 2 added, 0 changed, 0 destroyed |
| OIDC root post-deployment drift | No changes |
| Plan / apply OIDC authentication | Both successful |
| Apply environment approval gate | Pending approval observed; subsequent validation succeeded |
| Application state assessment | 26 managed resources and 5 data sources |
| Restricted planning policy deployment | 1 added, 0 changed, 0 destroyed; OIDC root now 3 managed resources |
| Live CI Terraform plan | Zero changes and zero drift on Windows and Linux; [baseline run 52652394134](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/actions/runs/52652394134) |
| Live isolation / deployed-role simulation | 9/9 and 13/13 passed; [isolation run 52654919054](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/actions/runs/52654919054) |
| CI apply | Not implemented or performed |

Offline CI does not access AWS. Authentication validation does not execute Terraform. The authenticated baseline workflow plans with state locking but does not apply. See the [Phase 15.11 security acceptance record](docs/phase15-11-plan-security-acceptance.md) for evidence, reproduction and limitations.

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

- AWS inventory and S3 writes are mocked in the Lambda tests. A manual invocation and a controlled scheduled invocation have separately passed deployment verification; broader repeated-run, failure-mode and content reconciliation tests remain future work.
- Manifest-last publication is a completion convention, not an atomic multi-object transaction. An ambiguous network failure may occur after S3 accepts a write.
- Repeated invocations are isolated, but retry idempotency is not implemented. Retries can create additional report sets. Terraform defines report expiration and noncurrent-version cleanup; retry idempotency and immediate cleanup of incomplete prefixes remain unimplemented.
- Partial results are deliberately returned rather than raised; they do not automatically trigger the Lambda asynchronous failure destination. Future monitoring must detect partial coverage separately from invocation errors.
- Restrict the reporting bucket and CloudWatch logs to authorized users. Reports can contain sensitive account and infrastructure metadata.

## Testing and validation — Phase 14

The final local validation on December 25, 2026 expanded the discovered unittest suite from 76 to 229 passing tests. Tests use synthetic resources, mocks and Botocore Stubber; the AWS paginator tests validate expected request parameters without issuing live AWS requests. The standalone simulated reporting validation remains separate from unittest discovery.

### Reproduce local validation

From the repository root with the Python 3.13 virtual environment activated:

```powershell
python -m pip install -r requirements-dev.txt
python -m pip check
python -m compileall -q src scripts
python -m ruff check src scripts
python -m ruff format --check src scripts
python -m scripts.test_reporting
```

```powershell
New-Item -ItemType Directory -Force -Path build/coverage/phase14-12
python -m coverage run --data-file=build/coverage/phase14-12/.coverage --branch --source=src -m unittest discover -s scripts -p "test_*.py" -q
python -m coverage report --data-file=build/coverage/phase14-12/.coverage -m
python -m coverage json --data-file=build/coverage/phase14-12/.coverage -o build/coverage/phase14-12/coverage.json
python scripts/check_coverage.py build/coverage/phase14-12/coverage.json
```

Stop on any unexpected nonzero exit code. The suite deliberately simulates AWS and reporting failures; error logs are expected in those tests when the unittest result is `OK`. No AWS credentials or deployment are required for these offline tests.

Generate optional XML and HTML evidence from the same coverage data:

```powershell
python -m coverage xml --data-file=build/coverage/phase14-12/.coverage -o build/coverage/phase14-12/coverage.xml
python -m coverage html --data-file=build/coverage/phase14-12/.coverage -d build/coverage/phase14-12/html
```

Coverage data and generated reports are ignored under `build/`. The XML report and gate script were produced in Phase 14 and subsequently integrated into the Phase 15 Python CI workflow.

### Measured results

| Metric | Phase 14 baseline | Final validation |
|---|---:|---:|
| Passing automated tests | 76 | 229 |
| Covered statements | 670/929 | 903/929 |
| Covered branches | 122/244 | 224/244 |
| Statement coverage | 72.12% | 97.20% |
| Branch coverage | 50.00% | 91.80% |
| Combined coverage | 67.52% | 96.08% |
| Missing statements | 259 | 26 |
| Missing branches | 122 | 20 |

The final regression run completed in 4.867 seconds and returned exit code 0. Ruff linting, formatting of 36 Python files, Python compilation and dependency integrity checks passed. Combined coverage counts both statements and branches; the terminal report rounds it to 96%.

| Discovered test suite | Passing tests |
|---|---:|
| Inventory orchestration | 14 |
| Main application | 7 |
| Regional analysis | 16 |
| Enhanced reporting v1.1 | 17 |
| S3 report publisher | 11 |
| Lambda integration | 11 |
| EC2 collector | 16 |
| EBS collector and pricing | 25 |
| RDS collector | 28 |
| S3 collector and configuration | 37 |
| Region discovery and filtering | 25 |
| Governance rules | 6 |
| FinOps analysis engine | 16 |
| **Total** | **229** |

Focused reviews passed 34 pagination-related tests (including names containing `propagated`), 13 authentication and permission tests, and 14 throttling and endpoint tests. These overlap the regression suite and are not additional tests. Collector tests cover EC2/EBS `NextToken`, RDS `Marker`, S3 `ContinuationToken`, empty pages, metadata, tags and API failures. S3 tests distinguish denied access from missing configuration. Region tests validate opt-in status, filtering and failure handling. FinOps tests cover illustrative storage savings, unknown pricing, prioritization and avoidance of double-counting.

### Coverage quality gates

| Requirement | Minimum | Observed |
|---|---:|---:|
| Application statements | 95% | 97.20% |
| Application branches | 90% | 91.80% |
| Application combined | 95% | 96.08% |
| EC2 statements / branches | 100% each | 28/28; 10/10 |
| EBS statements / branches | 100% each | 38/38; 12/12 |
| RDS statements / branches | 100% each | 56/56; 24/24 |
| S3 statements / branches | 100% each | 83/83; 34/34 |

All 11 gates passed with exit code 0. The gate requires branch-enabled Coverage.py JSON evidence and independently enforces the three application-level thresholds and eight collector-level thresholds. It returns nonzero for failed gates or invalid/missing required coverage data. Lint, format, compilation and dependency checks are separate commands.

Region discovery, tagging, pricing, the governance rules catalog, the FinOps engine, the Lambda handler and S3 publisher also achieved complete measured statement and branch coverage. Coverage is measured over `src`, not all repository scripts or infrastructure code. The remaining missing statements are in `src/inventory.py` (1), `src/main.py` (19) and `src/utils/reporting.py` (6). Complete measured coverage does not guarantee correctness for every AWS response, live IAM enforcement, retry timing or production reliability.

### Historical local validation

The standalone simulated reporting test passed with two synthetic resources, 11 reports, three findings, 50% tag compliance, 100% assessment coverage, $8 monthly and $96 annual potential savings. These values are synthetic, not actual billing data. Phase 10, Phase 11 and Phase 13 local regression runs each reported 76 passing tests. The Lambda integration suite uses synthetic inventories, executes actual analysis, reporting and publisher logic, and captures mocked S3 uploads. Live deployment evidence is documented separately below.

See [Phase 14 testing validation](docs/phase14-testing-validation.md) for the detailed local evidence and limitations.

## Infrastructure as code — Phase 11

The infrastructure implementation separates the remote-state bootstrap from the application root. The bootstrap provisions six S3-related resources. Phase 11 originally composed four application modules; the current root composes five after the Phase 13 Scheduler addition.

| Application module | Responsibility | Deployed resources |
|---|---|---:|
| `report-storage` | Private, versioned SSE-S3 report bucket, public access block, ownership, HTTPS policy and lifecycle | 7 |
| `iam` | Lambda execution role and three scoped inline policies | 4 |
| `lambda` | Python 3.13 ZIP-based inventory function | 1 |
| `monitoring` | Dedicated log group and three metric alarms | 4 |
| `scheduler` | Schedule group and daily schedule, dedicated IAM role/policy, two SQS queues and policies, Lambda failure policy and async configuration | 10 |
| **Application total** | | **26** |
| **Total including bootstrap** | | **32** |
| Separate OIDC administration root (Phase 15) | Two authentication roles and one inline planning policy | 3 |
| **Total managed across three roots** | | **35** |

### Remote state and security

- Separate bootstrap root with local state, versioned and encrypted S3 remote-state bucket, public access block, bucket-owner-enforced ownership and HTTPS-only policy.
- Development remote backend uses `inventory/dev/terraform.tfstate`, encryption and native S3 lockfiles.
- Backend and AWS provider account restrictions help prevent accidental deployment to the wrong account.
- Lambda discovery policies grant specific read-only API operations; report writes are restricted to `inventory/*` in the designated report bucket, and log writes to the dedicated log group's streams.
- The Lambda role does not grant Terraform state object access or inventory resource remediation permissions. Account-wide S3 discovery can still see bucket configuration metadata.
- Report objects expire after 90 days; noncurrent versions expire after 30 days; incomplete multipart uploads are aborted after seven days. Lifecycle processing is asynchronous.
- CloudWatch log retention is 30 days. Error and throttle alarms use a threshold of one; duration uses 80% of the configured timeout (240 seconds by default). Missing data is treated as not breaching. Notification actions are not configured initially.

### Deployment package and validation evidence

| Check | Result |
|---|---|
| Python regression tests | 76/76 passed |
| Ruff lint and format | Passed; 28 Python files formatted |
| Python compilation | Passed |
| Lambda ZIP size | 18,251,860 bytes (17.41 MiB) |
| Uncompressed ZIP contents | 24,641,150 bytes (23.50 MiB) |
| Archive entries | 2,310 |
| Pinned Python dependencies | 7 |
| ZIP integrity, CA bundle and required-file checks | Passed |
| Isolated archive import smoke test | Passed |
| Terraform module validation | 4/4 passed |
| Integrated Terraform plan | 16 additions, 0 updates, 0 deletions |
| Planned Lambda source hash compared with ZIP | Passed |
| Terraform recursive formatting and Git exclusions | Passed |

Validation date: December 23, 2026. The artifact was built with Python 3.13 and packages Boto3 1.44.23, Botocore 1.44.23 and their pinned dependencies. The smoke test verified imports from the extracted ZIP and the public CA certificate bundle without invoking the handler or accessing AWS. Filename checks are not a comprehensive secret scan.

The original 16 application resources and six bootstrap resources were deployed in Phase 12. Phase 13 added ten application resources, bringing the bootstrap/application subtotal to 32. Phase 15 added two authentication roles and one restricted inline planning policy in a separate root, bringing the last recorded managed-resource total to 35; data sources are excluded. Live Lambda behavior, selected IAM authorization tests, report delivery and alarm configuration have been verified. The protected bootstrap backup was user-confirmed as part of deployment authorization; no backup contents are published. EventBridge Scheduler is deployed; SNS notifications are not configured.

See [Terraform infrastructure documentation](terraform/README.md) for the detailed module configuration and deployment preparation.

## EventBridge scheduled inventory automation — Phase 13

The Scheduler module provisions a dedicated schedule group, a daily schedule, a scoped execution role and inline policy, two standard SQS queues and their transport security policies, a Lambda failure publication policy and an asynchronous invocation configuration. The ten-resource addition preserves the existing Lambda package and report storage.

| Operational setting | Configured value |
|---|---|
| Schedule expression | `cron(0 6 * * ? *)` |
| Time zone | `America/Chicago` |
| Daily schedule state | DISABLED |
| Flexible time window | OFF |
| Scheduler delivery retries / maximum age | 2 / 3,600 seconds |
| Lambda function-error retries / maximum age | 2 / 3,600 seconds |
| Failure queue type / encryption | Standard / SSE-SQS |
| Failure queue retention | 14 days |
| Failure queue visibility / long polling | 30 / 20 seconds |

The Scheduler execution role trust is restricted to the authorized account and designated schedule group. Its permissions allow invoking only the inventory Lambda and publishing only to the Scheduler delivery DLQ. Lambda's separate failure-destination permission is restricted to its execution failure queue. Both queues deny insecure transport and have no public access grants. Neither execution role has attached managed policies in the verified configuration.

Scheduler delivery success does not guarantee Lambda execution success. The two independent retry and failure paths address different failure modes. Repeated asynchronous deliveries can produce additional report sets; automatic replay and retry idempotency are not implemented. Partial inventory results return normally and require separate monitoring. Existing CloudWatch alarms have no notification actions configured.

The daily schedule remains disabled by default (`scheduler_enabled = false`). Enabling recurring execution requires explicit authorization and a reviewed Terraform plan. See the [Phase 13 validation record](docs/phase13-eventbridge-scheduling.md).

## Security baseline

| Control | Current or target behavior |
|---|---|
| Identity | Read-only discovery; separate scoped Lambda and Scheduler roles deployed and verified |
| Encryption | Detect unencrypted EBS and RDS storage and evaluate S3 encryption; private encrypted report bucket deployed and verified |
| Governance | Evaluate required tags and report findings |
| Remediation | No automatic resource deletion or modification |
| Data protection | Keep live inventory and credentials out of Git; invocation-specific temporary file cleanup tested |
| Report delivery | Manifest-last publication verified using mocks and manual and scheduled live report sets |
| Failure handling | Separate encrypted Scheduler DLQ and Lambda failure destination; configuration verified |
| Monitoring | CloudWatch log delivery, retention and alarm configuration verified |
| CI/CD | CI and OIDC validated; restricted planning and selected isolation checks passed; apply permissions and deployment workflow pending |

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

A dedicated Lambda execution role with explicit, least-privilege-oriented policies is deployed through Terraform and verified. The S3 publisher (separate from the S3 discovery collector) and function logging require:

| Permission | Intended scope |
|---|---|
| `s3:PutObject` | Designated report bucket and configured object prefix, including the completion manifest |
| `logs:CreateLogStream`, `logs:PutLogEvents` | Designated Lambda log group and streams |
| `sqs:SendMessage` | Designated Lambda asynchronous execution failure queue |
| KMS permissions, if using SSE-KMS | Only the selected reporting key and required operations |

Terraform defines the log group before Lambda creation, so the role does not grant `logs:CreateLogGroup`. The publisher does not need object read, delete or bucket administration privileges. The report bucket uses SSE-S3, so no KMS key permissions are included in the initial role. Selected permission simulations and manual and scheduled live invocations passed; these are not exhaustive authorization tests. The dedicated Scheduler role separately grants `lambda:InvokeFunction` on the inventory function and `sqs:SendMessage` on the Scheduler delivery DLQ. Neither role requires queue receive or deletion privileges for these paths.

Access-denied S3 configuration responses are recorded as incomplete evaluations rather than confirmed compliance failures.

The application also calls STS GetCallerIdentity, which does not require an explicit allow. Future collectors may require additional narrowly scoped permissions.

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
- [x] Dedicated least-privilege Lambda execution role deployed and validated for the tested scope.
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
- [x] Reusable Terraform modules and integrated development plan validated.
- [x] Lambda ZIP packaging and isolated archive smoke test validated.
- [x] Remote-state bootstrap deployed.
- [x] Application Terraform infrastructure deployed.
- [x] Encrypted S3 report storage configured and verified.
- [x] EventBridge Scheduler infrastructure configured and deployed with daily schedule disabled.
- [x] One-time scheduled invocation and report publication verified.
- [x] Separate Scheduler and Lambda failure destinations configured and security-checked.
- [ ] Deliberate failure delivery and retry/idempotency tests completed.
- [ ] Recurring schedule enabled following explicit authorization (optional operational decision).
- [x] CloudWatch execution monitoring validated for the first manual invocation.

### Testing and CI/CD

- [x] Python compilation validation completed.
- [x] Ruff code quality validation completed.
- [x] Simulated reporting validation confirmed.
- [x] Automated unit tests implemented.
- [x] Expand mocked AWS API tests at the individual collector level.
- [x] Validate 229 automated tests, including pagination, authentication, throttling and endpoint failure cases.
- [x] Measure statement and branch coverage and enforce 11 coverage gates locally.
- [x] GitHub Actions Python, Terraform static validation and Lambda package workflows implemented.
- [x] GitHub-to-AWS OIDC authentication and manual apply-environment approval validated.
- [x] Restricted plan authorization and controlled CI Terraform plan validated for the tested scope.
- [ ] Controlled deployment workflow and acceptance/failure checks completed.
- [x] Local Lambda integration and mocked S3 publication validated.
- [x] First end-to-end live AWS Lambda execution and report delivery validated; broader Phase 16 acceptance tests remain planned.
- [ ] Final architecture documentation completed.
- [ ] Actual deployment costs and cleanup results documented.

## Cost management

Local collector execution and mocked serverless tests do not provision AWS infrastructure. The deployed bootstrap bucket can incur storage and request charges. The deployed application incurs Lambda execution, S3 storage and request, CloudWatch logging and alarm charges as applicable. Scheduling and two SQS failure queues are deployed, but the recurring schedule remains disabled. Scheduler invocations and SQS requests may incur charges depending on usage and applicable allowances. Actual account billing has not yet been reconciled. The proposed AI extension is not deployed and would introduce additional model inference and related service costs; define token limits, usage alarms and a budget before enabling inference. Existing resources continue to incur their normal charges; API requests may also incur charges where applicable. EBS estimates use configurable illustrative `us-east-1` storage rates, not live billing data. Other regions and unconfigured volume types are reported as unpriced. The example rates below are illustrative; verify active rates in `src/config.py` before relying on estimates.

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

After serverless deployment, disable any schedule and review a Terraform destruction plan for project-owned application resources only. The report bucket is configured with `force_destroy = false`; preserve required reports and explicitly handle versioned objects before deletion. Keep the separate bootstrap state bucket until all dependent infrastructure and state have been safely retired. Its destruction is protected in the bootstrap configuration. Verify billing after cleanup.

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
- [x] Phase 10 — AWS Lambda handler and S3 publisher
- [x] Phase 11 — Terraform infrastructure (merged and published)
- [x] Phase 12 — AWS deployment (live validation and publication complete)
- [x] Phase 13 — EventBridge scheduled automation (merged and published; daily schedule disabled)
- [x] Phase 14 — Expanded automated unit testing and collector-level coverage (merged and published)
- [ ] Phase 15 — GitHub Actions CI/CD pipeline (11/14 milestones complete after acceptance publication; Phase 15.12 next)
- [ ] Phase 16 — Deployment validation
- [ ] Phase 17 — Final architecture documentation and portfolio evidence

Future enhancements: multi-account inventory, AWS Organizations integration, AWS Cost Explorer integration, AWS Pricing API integration, RDS cluster-level governance, S3 Storage Lens integration, automated notifications and centralized FinOps dashboards.

## GRIDHACKER AI — proposed expansion (Phases 18–23)

The AI roadmap is an optional extension to the original 17-phase project. No AI code, IAM grants, infrastructure, model invocation or evaluation results are claimed. Keep the existing deterministic inventory and governance engine authoritative; AI-generated recommendations would be advisory, not verified facts or deployment approvals.

```mermaid
flowchart TD
    INV[Existing inventory and deterministic analysis] --> S3[Existing completed report sets in private S3]
    S3 -. proposed .-> SAN[Separate AI analysis component: scoped retrieval and data sanitization]
    SAN -. proposed .-> BR[Amazon Bedrock foundation model]
    BR -. proposed .-> VAL[Output validation and evidence references]
    VAL -. proposed .-> OUT[Advisory summaries and inventory questions]
    VAL -. proposed .-> HUMAN[Human review of proposed changes]
```

| Phase | Proposed objective | Status |
|---|---|---|
| 18 | Bedrock integration and dedicated AI identity/configuration | Concept |
| 19 | Executive summaries and evidence-grounded governance/FinOps explanations | Concept |
| 20 | Natural-language inventory assistant and scoped report retrieval | Concept |
| 21 | AI-assisted DevSecOps and sanitized Terraform plan interpretation | Concept |
| 22 | AI security, guardrails, evaluations, observability and spending controls | Concept |
| 23 | AI dashboard, controlled deployment and portfolio demonstration | Concept |

Design boundaries: process only authorized report sets, distinguish publication completeness from scan success, minimize sensitive input, treat report content as untrusted, validate model output against source evidence, and require human authorization for any infrastructure change. The model would not hold deployment credentials, override CI gates or autonomously execute remediation. Model selection, retrieval architecture, costs and evaluation criteria remain subject to design and testing. Proprietary invention details, if any, are outside this public roadmap and should be reviewed separately before disclosure.

## Implementation progress

Implementation and publication milestone: **14 of 17 original phases (82.4%)**. Phase 15 is in progress with 11 of 14 milestones complete (78.6%) after this acceptance record is published. The proposed AI expansion (Phases 18–23) is tracked separately and is not included in the original progress denominator. These counts measure project milestones, not production readiness.

![Implementation Progress](https://img.shields.io/badge/Implementation%20Progress-82%25-FF1A1A?style=for-the-badge)
![Collectors](https://img.shields.io/badge/Collectors-4%20of%204-success?style=for-the-badge)
![Automated Tests](https://img.shields.io/badge/Tests-229%2F229-success?style=for-the-badge)
![Combined Code Coverage](https://img.shields.io/badge/Code%20Coverage-96.08%25-success?style=for-the-badge)
![Coverage Gates](https://img.shields.io/badge/Coverage%20Gates-11%2F11-success?style=for-the-badge)
![Scan Coverage](https://img.shields.io/badge/Phase%209%20Scan%20Coverage-100%25-success?style=for-the-badge)
![Reporting](https://img.shields.io/badge/Reports-11-blue?style=for-the-badge)
![Schema](https://img.shields.io/badge/Schema-v1.1-blue?style=for-the-badge)
![Deployment](https://img.shields.io/badge/Deployment-Live%20validated-success?style=for-the-badge)

### Live multi-region validation — December 23, 2026

The following historical Phase 9 aggregated results were observed in a local live AWS execution in an earlier lab environment. They do not describe the current Terraform deployment account. No raw inventory files or AWS account identifiers are included here.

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
| Lambda handler and S3 report publisher | Deployed; first live invocation and publication verified |
| Terraform, IAM and CloudWatch | Deployed; live security and monitoring verified |
| EventBridge Scheduler | Deployed; controlled scheduled execution verified; daily disabled |
| Automated testing | 229 tests passed; 11 coverage gates passed locally and in CI |
| GitHub Actions CI/CD | CI, OIDC and controlled planning validated; deployment approval in development |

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
| Live Lambda deployment | Not part of these local tests; see Phase 12 evidence |

The successful Lambda integration tests demonstrate local application behavior at mocked AWS boundaries. The earlier live inventory results describe the CLI execution, not a deployed Lambda.

### Live serverless deployment validation — December 23–25, 2026

| Metric | Observed result |
|---|---:|
| Terraform bootstrap / application resources | 6 / 16 |
| Security checks / IAM simulations | 21/21 / 4/4 |
| Lambda HTTP status / inventory status | 200 / SUCCESS |
| Collector executions / successful / failed | 10 / 10 / 0 |
| Scan coverage (selected scope) | 100% |
| Resources discovered / findings | 10 / 33 |
| Inventory collection duration | 6.834 s |
| Lambda handler duration / billed duration | 7,752.8 / 8,542 ms |
| Cold-start initialization | 788.88 ms |
| Maximum memory / configured | 130 / 512 MB (25.39%) |
| Published reports / manifest | 11 / 1 |
| Object encryption | 12/12 AES256 |
| Report set size | 102,499 bytes |
| Matching Lambda system logs | START, END, REPORT |
| CloudWatch alarms / log retention | 3 verified / 30 days |
| Observed invocations / errors / throttles in metric window | 1 / 0 / 0 |
| Saved post-deployment plan | No changes |

This is one successful manual execution in the current lab, not a load test or a guarantee of all-account coverage. CloudWatch metrics aggregate by function and time window, not request ID. Alarm actions are disabled, and partial collection results do not necessarily produce invocation errors. The report check validates the exact object set, manifest and metadata, not every report field. See [sanitized deployment evidence](docs/phase12-deployment-validation.md) for the detailed validation record.

### Live scheduled execution validation — December 25, 2026

| Metric | Observed result |
|---|---:|
| Scheduler module additions / changes / deletions | 10 / 0 / 0 |
| Bootstrap / application / total managed resources | 6 / 26 / 32 |
| Lambda and S3 security checks | 22/22 |
| Scheduler configuration checks | 24/24 |
| Scheduled test time (UTC) | 23:42 |
| Observed Scheduler invocation attempts / Lambda invocations | 1 / 1 |
| Collector scans / successful / failed | 10 / 10 / 0 |
| Scan execution coverage (configured scope) | 100% |
| Inventory / publication status | SUCCESS / COMPLETE |
| Reports / manifest | 11 / 1 |
| Encrypted nonempty objects | 12/12 |
| Report set size | 102,488 bytes |
| Lambda duration / billed duration | 7,001.73 / 7,798 ms |
| Maximum memory / configured | 130 / 512 MB (25.39%) |
| Lambda errors / throttles / asynchronous drops | 0 / 0 / 0 measured |
| Failure queue visible / in-flight / delayed | 0 / 0 / 0 each (approximate) |
| Temporary schedule | Removed |
| Permanent daily schedule | DISABLED |
| Post-test Terraform plan | No changes; exit code 0 |

The initial verifier incorrectly required individual collector completion logs. The application SUCCESS message was present, but the individual completion messages were not observed. The corrected verifier confirmed the exact ten collector records using `scan_coverage.csv`, overall schema and status using `scan_coverage.json`, and validated the manifest, object encryption and content types. No application, Lambda package or Terraform changes were required. The reason for missing individual collector log messages was not established.

The initial successful observation ended at 23:54:39 UTC, before the full retry window elapsed. A follow-up verification through approximately 01:47 UTC on December 26 passed with the full configured retry observation window elapsed (approximately 125 minutes after the scheduled time). It still observed one Scheduler attempt and one Lambda invocation, one completed report set, no measured Lambda errors, throttles or asynchronous drops, and zero approximate queue counts. Correlation is by isolated test window, not by an application-logged schedule ARN. Metrics are aggregate; absent error datapoints are not measured zeros. Approximate queue counts do not establish failure-delivery behavior. Deliberate failure delivery and retry idempotency tests remain pending. These results establish one successful scheduled execution, not continuous production reliability or all-service inventory coverage.

### Next milestone

Proceed to **Phase 15.12 — Controlled Terraform deployment approval** after this acceptance record is merged. Design the private immutable plan and package review path, scoped deployment identity, manual approval and stale-plan protections before enabling CI apply. Keep recurring inventory disabled unless explicitly authorized. Complete Phases 16–17 before beginning the proposed AI roadmap.

**Last updated:** December 29, 2026 (Central time; final isolation execution December 30 UTC).

```text
CORE SYSTEM ............ OPERATIONAL (LAB)
CLOUD INVENTORY ........ VALIDATED
GOVERNANCE / FINOPS .... VALIDATED
CONTINUOUS INTEGRATION . VALIDATED
OIDC AUTHENTICATION .... VALIDATED
CONTROLLED PLANNING .... VALIDATED
CONTROLLED DEPLOYMENT .. IN DEVELOPMENT
AI INTELLIGENCE ........ PLANNED
PRODUCTION RELEASE ..... PENDING
```

**BLACK ARROW CLOUD TECHNOLOGIES** — *The Grid is vast. Make nothing invisible.*

## References

- [Boto3 documentation](https://boto3.amazonaws.com/v1/documentation/api/latest/index.html)
- [Amazon EC2 documentation](https://docs.aws.amazon.com/ec2/)
- [Amazon EBS documentation](https://docs.aws.amazon.com/ebs/)
- [AWS Lambda](https://docs.aws.amazon.com/lambda/)
- [Amazon EventBridge](https://docs.aws.amazon.com/eventbridge/)
- [EventBridge Scheduler](https://docs.aws.amazon.com/scheduler/latest/UserGuide/what-is-scheduler.html)
- [Lambda asynchronous invocation](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async.html)
- [Amazon SQS](https://docs.aws.amazon.com/sqs/)
- [Terraform AWS provider](https://registry.terraform.io/providers/hashicorp/aws/latest/docs)
- [GitHub Actions OIDC](https://docs.github.com/en/actions/security-for-github-actions/security-hardening-your-deployments/about-security-hardening-with-openid-connect)
- [Amazon Bedrock documentation — proposed integration](https://docs.aws.amazon.com/bedrock/)

## Author

**Eric P. Francis** — Black Arrow Cloud Engineering Portfolio

[LinkedIn](https://www.linkedin.com/in/eric-p-francis/)
