# Black Arrow Inventory — Terraform Infrastructure

## Overview

This Terraform implementation provisions the serverless
infrastructure supporting the Black Arrow AWS Resource
Inventory and FinOps Automation Platform.

The architecture uses reusable Terraform modules,
remote state management, scoped IAM permissions,
encrypted report storage, centralized monitoring, and scheduled
inventory execution with separate delivery and execution failure queues.

**Deployment baseline (December 25, 2026):** The bootstrap and application
infrastructure are deployed in an authorized personal AWS lab. Phase 13
EventBridge scheduling has passed a controlled one-time integration test
and post-test drift verification. The permanent daily schedule remains
`DISABLED`. Phase 13 documentation publication and merge into `main` are
pending. This is a lab implementation, not a production certification.

## Architecture

```mermaid
flowchart TD
    BOOT[Terraform bootstrap root] --> STATE[Encrypted S3 remote state]
    TF[Terraform development root] --> STATE
    TF --> IAM[Lambda execution role]
    TF --> LAMBDA[AWS Lambda - Python 3.13]
    TF --> S3[Private encrypted S3 report storage]
    TF --> CW[CloudWatch logs and alarms]
    TF --> GROUP[EventBridge schedule group]
    TF --> SIAM[Scheduler execution role]
    TF --> SDQ[SQS Scheduler delivery failure queue]
    TF --> LDQ[SQS Lambda execution failure queue]
    ZIP[Python deployment ZIP] --> LAMBDA
    IAM --> LAMBDA
    GROUP --> EB[Daily schedule - disabled]
    GROUP -. controlled test .-> TEST[Temporary one-time schedule]
    EB -. configured invocation .-> SIAM
    TEST --> SIAM
    SIAM -->|Asynchronous invocation| LAMBDA
    SIAM -->|Undeliverable events| SDQ
    LAMBDA -->|Exhausted or expired async events| LDQ
    LAMBDA --> EC2[Regional EC2 and EBS]
    LAMBDA --> RDS[Regional Amazon RDS]
    LAMBDA --> S3META[Account-wide S3 metadata]
    LAMBDA -->|11 reports and manifest| S3
    LAMBDA --> CW
```

The two failure queues address different failure boundaries. Scheduler
handles failures delivering an invocation; Lambda handles failures
processing an accepted asynchronous event. A successful Scheduler delivery
alone does not establish successful application execution. The temporary
schedule shown in the diagram was used for testing and has been removed.

## Infrastructure Components

| Module | Purpose | Resources |
|---|---|---:|
| Bootstrap | Remote state infrastructure | 6 |
| Report Storage | Secure inventory reports | 7 |
| IAM | Lambda execution permissions | 4 |
| Lambda | Serverless inventory execution | 1 |
| Monitoring | Logs and metric alarms | 4 |
| Scheduler | Schedule, group, IAM, SQS and Lambda asynchronous configuration | 10 |
| **Application subtotal** | **Development root (five modules)** | **26** |
| **Total** | **Deployed managed resources, including bootstrap** | **32** |

Bootstrap and application infrastructure are managed
through separate Terraform root configurations.

## Directory Structure

```text
terraform/
├── README.md
├── bootstrap/
├── environments/
│   └── dev/
└── modules/
    ├── iam/
    ├── lambda/
    ├── monitoring/
    ├── report-storage/
    └── scheduler/
        ├── main.tf
        ├── outputs.tf
        ├── variables.tf
        └── versions.tf
```

## Technology Baseline

- Terraform 1.17.3
- AWS provider 6.75.0
- Python 3.13
- PowerShell
- AWS Lambda
- Amazon S3
- AWS IAM
- Amazon CloudWatch
- Amazon EventBridge Scheduler
- Amazon SQS

## Remote State Management

The Terraform development environment uses an S3
remote backend with:

- Server-side encryption
- S3 bucket versioning
- Native S3 state locking
- Public access restrictions
- Bucket owner enforced ownership
- HTTPS-only bucket access
- AWS account restrictions

Bootstrap infrastructure is managed using separate
local Terraform state.

Actual backend configuration and Terraform state files
are excluded from version control. The development backend uses
`inventory/dev/terraform.tfstate`, encryption and native S3 lockfiles.
Do not migrate state or recreate the bootstrap bucket merely to update
an existing deployment.

## Lambda Configuration

| Setting | Value |
|---|---|
| Function | blackarrow-inventory-dev |
| Runtime | Python 3.13 |
| Architecture | x86_64 |
| Memory | 512 MB |
| Timeout | 300 seconds |
| Ephemeral Storage | 512 MB |
| Deployment Type | ZIP |
| Handler | src.lambda_handler.lambda_handler |
| Networking | No customer VPC attachment |
| Asynchronous function-error retries | 2 |
| Maximum asynchronous event age | 3600 seconds |
| Asynchronous failure destination | Dedicated standard SQS queue |

## Inventory Scope

The initial development configuration includes:

- us-east-1
- us-east-2
- us-west-2

The application performs regional EC2, EBS and RDS
discovery and account-wide S3 bucket discovery.

Inventory discovery is read-only. The application
does not automatically remediate AWS resources.

## Security Controls

- Dedicated Lambda execution role
- Explicit inventory discovery permissions
- Scoped S3 report publication permissions
- Scoped CloudWatch log stream permissions
- No Terraform state object access granted to Lambda
- No inventory resource modification permissions
- AWS provider account restrictions
- S3 backend account restrictions
- No public Lambda function URL
- No credentials committed to source control (repository policy)
- Separate Scheduler execution role, trusted only by `scheduler.amazonaws.com`
  for the authorized source account and designated schedule group ARN
- Scheduler invocation permission limited to the inventory Lambda ARN
- Scheduler `sqs:SendMessage` limited to its delivery failure queue
- Fourth Lambda inline policy limited to `sqs:SendMessage` on its execution
  failure queue; original discovery, publication and logging policies retained
- No attached managed policies on either verified execution role
- Both SQS queues use SQS-managed server-side encryption and deny insecure transport
- No public queue access grants configured

## Report Storage

Reports are published beneath the inventory/ prefix
in a dedicated S3 bucket.

Storage controls include:

- SSE-S3 encryption
- Versioning
- Public access blocking
- HTTPS-only access
- 90-day current report expiration
- 30-day noncurrent version expiration
- Seven-day incomplete multipart upload cleanup

Each completed publication contains eleven reports
and a publication manifest (12 S3 objects). The manifest is uploaded last.
`COMPLETE` describes publication; check `inventory_status` and the coverage
reports separately before interpreting findings.

## EventBridge Scheduler Module

Location: `modules/scheduler/`. This module adds ten managed resources to
the development root; its caller-identity data source is not a managed resource.

| Resource | Count |
|---|---:|
| `aws_sqs_queue` | 2 |
| `aws_sqs_queue_policy` | 2 |
| `aws_iam_role` | 1 |
| `aws_iam_role_policy` | 2 |
| `aws_scheduler_schedule_group` | 1 |
| `aws_scheduler_schedule` | 1 |
| `aws_lambda_function_event_invoke_config` | 1 |
| **Total** | **10** |

The two inline policies belong to different roles: one is attached to the
new Scheduler role, and one to the existing Lambda role. The fourth Lambda
inline policy is counted in the Scheduler module, not the original IAM module.

### Development scheduling inputs

| Root input | Default |
|---|---|
| `scheduler_enabled` | `false` |
| `scheduler_expression` | `cron(0 6 * * ? *)` |
| `scheduler_timezone` | `America/Chicago` |
| `scheduler_maximum_retry_attempts` | 2 |
| `scheduler_maximum_event_age_seconds` | 3600 |
| `lambda_async_maximum_retry_attempts` | 2 |
| `lambda_async_maximum_event_age_seconds` | 3600 |
| `failure_queue_retention_seconds` | 1209600 |

The configured daily schedule runs at 6:00 AM Central when enabled, with
flexible time window `OFF`. The permanent schedule is currently disabled.
The invocation payload contains Scheduler context placeholders for schedule
ARN, scheduled time, execution ID and attempt number; the application does
not yet persist these identifiers for direct invocation correlation.

The module exports schedule and group identifiers, role identifiers, failure
queue names/ARNs/URLs and operational configuration maps. The development
root exposes the relevant outputs for verification utilities. Configuration
outputs are not a substitute for querying actual AWS resource settings.

### Failure handling

| Setting | Scheduler delivery DLQ | Lambda execution failure destination |
|---|---|---|
| Queue suffix | `-scheduler-dlq` | `-lambda-failure` |
| Queue type | Standard | Standard |
| Encryption | SSE-SQS | SSE-SQS |
| Retention | 14 days | 14 days |
| Visibility timeout | 30 seconds | 30 seconds |
| Long polling | 20 seconds | 20 seconds |
| Insecure transport | Denied | Denied |
| Automatic replay | Not configured | Not configured |

Scheduler retries delivery failures independently of Lambda's function-error
retries. Lambda can also retry throttling and system errors subject to the
asynchronous event age. Failure records may contain sensitive metadata;
restrict access to authorized operators. No automatic replay is implemented.

## Monitoring

CloudWatch monitoring includes:

| Monitoring Component | Configuration |
|---|---|
| Log retention | 30 days |
| Error alarm | 1 or more errors |
| Duration alarm | 80% of Lambda timeout |
| Throttle alarm | 1 or more throttles |

Alarm actions are disabled in the deployed baseline; SNS notifications are
not configured. Scheduler and Lambda metrics are queried during operational
verification. Dedicated failure-queue alarms and missing-run alerts are not
implemented.

Partial inventory failures require additional
application-level monitoring because a partial
inventory result does not necessarily produce a
Lambda invocation error.

## Deployment Packaging

Build the Lambda deployment archive from the
project root:

```powershell
.\scripts\build_lambda.ps1
```

The build process installs pinned Python dependencies,
packages application source, validates the archive,
checks required files, and calculates a SHA-256 hash.

Generated deployment artifacts are excluded from Git. Preserve the existing
reviewed deployment ZIP when performing scheduling-only or drift checks;
rebuilding can change its hash and propose an unintended Lambda update.

## Development Environment Initialization

Before initialization:

1. Configure the authorized AWS lab profile.
2. Set TF_VAR_expected_account_id independently.
3. Configure the local S3 backend file.
4. Ensure the reviewed Lambda deployment archive exists; build only when needed.
5. Verify the active AWS account.

From the project root, verify authorization before initializing or planning.
Use an approved credential session without conflicting environment access keys.
The expected account ID must be independently verified, not copied from the
current STS identity.

```powershell
$env:AWS_PROFILE = "blackarrow-lab"
$env:AWS_DEFAULT_REGION = "us-east-1"
$env:TF_VAR_expected_account_id = (Read-Host "Authorized lab account ID").Trim()
$activeAccount = aws sts get-caller-identity --query Account --output text --no-cli-pager
if ($LASTEXITCODE -ne 0 -or $env:TF_VAR_expected_account_id -notmatch '^\d{12}$' -or $activeAccount -ne $env:TF_VAR_expected_account_id) {
    throw "AWS account verification failed."
}

cd terraform/environments/dev
terraform init "-backend-config=backend.local.tfbackend" "-lockfile=readonly" "-input=false"
if ($LASTEXITCODE -ne 0) { throw "Terraform initialization failed." }
$workspace = terraform workspace show
if ($LASTEXITCODE -ne 0 -or $workspace -ne "default") { throw "Unexpected workspace." }
terraform validate
if ($LASTEXITCODE -ne 0) { throw "Terraform validation failed." }
```

Generate an infrastructure plan:

```powershell
terraform plan "-out=dev.tfplan" "-var=scheduler_enabled=false" "-input=false" "-lock-timeout=60s" "-detailed-exitcode"
$planExitCode = $LASTEXITCODE
$planExitCode
```

Exit code `0` indicates no proposed changes, `1` a planning error, and `2`
a successful plan with proposed changes. Review the complete plan locally
before approving any deployment; never apply a plan just to verify drift.
The initial deployments are already complete. Do not enable recurring
execution without explicit authorization and a fresh reviewed plan.

## Validation Results

Historical Phase 11 validation date: December 23, 2026.

| Validation | Result |
|---|---|
| Automated Python tests | 76 of 76 passed |
| Ruff linting | Passed |
| Python formatting | Passed |
| Python compilation | Passed |
| Lambda archive validation | Passed |
| Lambda archive smoke test | Passed |
| Terraform module validation | 4 of 4 passed |
| Integrated Terraform plan | Passed |
| Deployment package hash verification | Passed |
| Terraform formatting | Passed |
| Git exclusion validation | Passed |

### Initial Infrastructure Plan — Phase 11/12 (historical)

```text
Plan: 16 to add, 0 to change, 0 to destroy.
```

| Application Module | Planned Resources |
|---|---:|
| Report Storage | 7 |
| IAM | 4 |
| Lambda | 1 |
| Monitoring | 4 |
| Total | 16 |

### Phase 13 Deployment and Validation — December 25, 2026

The scheduling deployment added ten resources without updating or deleting
existing managed resources. Adding the failure policy and async configuration
does extend the existing Lambda role's effective permissions and invocation
behavior; the function ZIP was unchanged.

```text
Plan: 10 to add, 0 to change, 0 to destroy.
Apply complete! Resources: 10 added, 0 changed, 0 destroyed.
```

| Validation | Result |
|---|---|
| Integrated Terraform validation (five child modules) | Passed |
| Python regression tests | 76/76 passed |
| Ruff linting and formatting | Passed; 28 Python files formatted |
| PowerShell syntax checks | 9/9 passed |
| Lambda and S3 live security checks | 22/22 passed |
| Scheduler live configuration checks | 24/24 passed |
| Combined live checks | 46/46 passed (two suites, some overlapping scope) |
| Post-test drift plan | No changes; detailed exit code 0 |
| Development managed resource count | 26 |
| Permanent daily schedule | DISABLED |

### Controlled scheduled execution

A temporary one-time schedule in the existing schedule group was created
with explicit authorization for December 25, 2026 at 23:42 UTC
(5:42 PM CST), with automatic deletion after completion. The daily
schedule was not enabled or modified.

| Observed metric | Result |
|---|---|
| Scheduler invocation attempts / Lambda invocations | 1 / 1 |
| Successful collector scans / failed scans | 10 / 0 |
| Selected regional scope | 3 regions, plus account-wide S3 |
| Inventory status / publication status | SUCCESS / COMPLETE |
| Reports / manifest | 11 / 1 |
| Nonempty encrypted S3 objects | 12/12 |
| Published bytes | 102,488 |
| Lambda duration / billed duration | 7,001.73 / 7,798 ms |
| Maximum memory / allocation | 130 / 512 MB |
| Lambda errors / throttles / async drops | 0 / 0 / 0 (measured) |
| Failure queue counts | 0 visible, 0 in flight, 0 delayed (approximate, each queue) |
| Temporary schedule removed | Confirmed |
| Permanent schedule state | DISABLED |

The initial execution verifier incorrectly required ten collector success
log messages. CloudWatch contained an application success completion but no
matching individual collector completion messages. The corrected verifier
validates collector scope, success and absence of recorded collector errors
from `scan_coverage.csv` and checks schema and overall success in the JSON
coverage report. No Lambda rebuild or infrastructure change was required.

The initial observation ended at 23:54:39 UTC, before the full retry
window elapsed. A later retry-window observation remains outstanding.
Metrics are aggregated by schedule group or function and time window;
missing datapoints are not measured zeros. Correlation is by isolated test
window rather than a logged schedule ARN. Empty queues are approximate.
Deliberate failure delivery was not tested. This is one successful observed
scheduled run, not a load test or proof of all-account resource coverage.

## Operational Verification

Run from the project root in the authorized lab session:

```powershell
.\scripts\verify_deployment_security.ps1
.\scripts\verify_inventory_scheduler.ps1
```

The security script checks the four expected Lambda inline policies.
The Scheduler verifier checks live schedule settings, trust policies,
permissions, queue encryption and transport policies, async configuration
and deployed Lambda package identity. Both are read-only.

For an explicitly authorized new integration test, use
`start_inventory_scheduler_test.ps1`. It creates a temporary one-time
schedule; do not run it for verification of an existing test.

To verify an existing test, supply its actual local evidence file:

```powershell
$evidenceFile = Read-Host "Existing scheduler test evidence JSON path"
.\scripts\verify_inventory_scheduler_execution.ps1 -EvidenceFile $evidenceFile
```

Use `diagnose_inventory_scheduler_execution.ps1` with the same `-EvidenceFile`
argument if application or report verification is inconclusive. Do not create
another test or manually invoke Lambda merely because telemetry is delayed.
These verification and diagnostic utilities do not consume or delete queue
messages. Local evidence is stored beneath ignored `build/invocations/`.

### Post-test drift check

After account and workspace verification, from `terraform/environments/dev`:

```powershell
terraform plan "-out=scheduler-drift-check.tfplan" "-var=scheduler_enabled=false" "-input=false" "-lock-timeout=60s" "-detailed-exitcode"
$driftExitCode = $LASTEXITCODE
$driftExitCode
```

Expected exit code: `0`. A different result requires investigation; do not
apply a drift verification plan. The actual Phase 13 drift check returned
zero proposed changes. Terraform drift checks cover managed resources;
separate live checks confirmed removal of the temporary test schedule.

## Deployment Status

- Bootstrap: deployed (6 resources).
- Development application: deployed (26 resources across five modules).
- Total: 32 Terraform-managed resources across two roots.
- Phase 12 manual Lambda execution: SUCCESS; 21/21 live security checks
  and 4/4 selected IAM simulations passed at that historical checkpoint.
- Phase 13 scheduled execution: observed SUCCESS; 10/10 configured scans,
  11 reports and one completion manifest verified.
- Phase 13 live security and configuration checks: 46 passed across two suites.
- Post-test Terraform plan: no changes.
- EventBridge scheduling: deployed and one-time execution validated;
  permanent daily schedule disabled.
- GitHub Actions CI/CD: pending.

See [Phase 12 Deployment Validation](../docs/phase12-deployment-validation.md)
for the original manual deployment evidence and
[Phase 13 EventBridge Scheduling](../docs/phase13-eventbridge-scheduling.md)
for the scheduling deployment, validation record and limitations.

## Cost and Evidence Handling

While the schedule is disabled, it generates no recurring scheduled
invocations. SQS requests, Lambda execution, S3 storage and requests, and
CloudWatch usage may incur charges as applicable. No actual billing
reconciliation has been performed. SSE-SQS does not require a separate
customer-managed KMS key for these queues. Review pricing and billing before
enabling recurring execution.

Keep actual account IDs, bucket identifiers, credentials, local backend
configuration, state, saved plans (including JSON exports), raw inventory
reports and local invocation evidence out of the public repository. Publish
only sanitized aggregate results. Git exclusions and account-ID checks are
not comprehensive secret scans.

## Future Enhancements

- Deliberate failure-destination delivery tests and retry-window follow-up
- SNS alarm notifications and failure-queue alarms
- Partial inventory failure metrics and missing-run detection
- Schedule-context correlation and retry idempotency
- Expanded collector-level testing
- GitHub Actions deployment pipelines
- Automated deployment verification and broader acceptance testing

## Author

Eric Francis

Black Arrow Cloud Engineering Portfolio
