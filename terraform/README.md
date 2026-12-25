# Black Arrow Inventory — Terraform Infrastructure

## Overview

This Terraform implementation provisions the serverless
infrastructure supporting the Black Arrow AWS Resource
Inventory and FinOps Automation Platform.

The architecture uses reusable Terraform modules,
remote state management, scoped IAM permissions,
encrypted report storage, and centralized monitoring.

## Architecture

```mermaid
flowchart TD
    TF[Terraform Development Root]
    STATE[S3 Remote State]
    ZIP[Python Deployment ZIP]
    IAM[IAM Execution Role]
    LAMBDA[AWS Lambda]
    S3[S3 Report Storage]
    CW[CloudWatch Monitoring]
    EC2[EC2 and EBS]
    RDS[Amazon RDS]
    S3META[S3 Bucket Metadata]
    EB[Future EventBridge Schedule]

    TF --> STATE
    TF --> IAM
    TF --> LAMBDA
    TF --> S3
    TF --> CW

    ZIP --> LAMBDA
    IAM --> LAMBDA

    EB -.-> LAMBDA

    LAMBDA --> EC2
    LAMBDA --> RDS
    LAMBDA --> S3META
    LAMBDA --> S3
    LAMBDA --> CW
```

## Infrastructure Components

| Module | Purpose | Resources |
|---|---|---:|
| Bootstrap | Remote state infrastructure | 6 |
| Report Storage | Secure inventory reports | 7 |
| IAM | Lambda execution permissions | 4 |
| Lambda | Serverless inventory execution | 1 |
| Monitoring | Logs and metric alarms | 4 |
| Total | Target infrastructure | 22 |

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
    └── report-storage/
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
are excluded from version control.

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
- No credentials committed to source control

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
and a publication manifest.

## Monitoring

CloudWatch monitoring includes:

| Monitoring Component | Configuration |
|---|---|
| Log retention | 30 days |
| Error alarm | 1 or more errors |
| Duration alarm | 80% of Lambda timeout |
| Throttle alarm | 1 or more throttles |

Alarm notifications are configurable but are not
connected to SNS in the initial deployment.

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

Generated deployment artifacts are excluded from Git.

## Development Environment Initialization

Before initialization:

1. Configure the authorized AWS lab profile.
2. Set TF_VAR_expected_account_id independently.
3. Configure the local S3 backend file.
4. Build the Lambda deployment archive.
5. Verify the active AWS account.

Initialize and validate:

```powershell
cd terraform/environments/dev

terraform init "-backend-config=backend.local.tfbackend"

terraform validate
```

Generate an infrastructure plan:

```powershell
terraform plan "-out=dev.tfplan" "-input=false" "-lock-timeout=60s"
```

Review the complete plan before approving any deployment.

## Validation Results

Validation date: December 23, 2026.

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

### Initial Infrastructure Plan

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

## Deployment Status

- Bootstrap infrastructure: Deployed (6 resources)
- Application infrastructure: Deployed (16 resources)
- Live Lambda execution: SUCCESS
- Security verification: 21/21 passed
- IAM policy simulations: 4/4 passed
- Live inventory coverage: 100%
- S3 report publication: 11 reports and 1 manifest verified
- CloudWatch operational verification: Passed
- Post-deployment Terraform plan: No changes
- EventBridge scheduling: Pending
- GitHub Actions CI/CD: Pending

See [Phase 12 Deployment Validation](../docs/phase12-deployment-validation.md)
for detailed operational evidence and remaining limitations.


## Future Enhancements

- EventBridge scheduled inventory execution
- SNS alarm notifications
- Partial inventory failure metrics
- Expanded collector-level testing
- GitHub Actions deployment pipelines
- Automated deployment verification

## Author

Eric Francis

Black Arrow Cloud Engineering Portfolio
