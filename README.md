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

This project in the Black Arrow cloud engineering portfolio establishes a repeatable AWS resource inventory and FinOps analysis platform. It demonstrates Python automation, AWS API integration, resource governance, security assessment and cost visibility, with a planned transition to scheduled serverless execution and infrastructure as code.

> **Project status (December 12, 2026):** Local development through the EC2 and EBS collectors is complete based on reported progress. RDS, S3, multi-region reporting, automated testing and serverless deployment remain planned. This is a personal lab, not a production-certified environment.

## Objectives

- Discover AWS resources using paginated boto3 API calls.
- Identify stopped EC2 instances and unattached EBS volumes for review.
- Evaluate encryption and required resource tags.
- Estimate recurring EBS storage charges using configurable regional rates.
- Extend inventory coverage to RDS, S3 and multiple AWS regions.
- Generate structured JSON and CSV reports.
- Deploy scheduled inventory automation using Lambda, EventBridge and Terraform.
- Implement automated tests and GitHub Actions validation.

## Architecture

### AWS — current implementation

```mermaid
flowchart TD
    U[Local Python execution] --> M[src/main.py]
    M --> STS[STS caller identity]
    M --> E[EC2 collector]
    M --> V[EBS collector]
    E --> A[DescribeInstances]
    V --> B[DescribeVolumes]
    E --> T[Tag compliance utility]
    V --> T
    V --> P[Storage pricing utility]
    E --> I[Combined inventory]
    V --> I
    I --> O[Console JSON and summary]
```

The application uses the active AWS credential chain and a configurable region, defaulting to `us-east-1`. Collectors perform read-only discovery and return resource metadata and findings. No automated remediation is performed.

### AWS — target serverless architecture (planned)

```mermaid
flowchart TD
    S[EventBridge schedule] --> L[Lambda Python 3.13]
    L --> C[Resource collectors]
    C --> E[EC2 and EBS]
    C --> R[RDS]
    C --> B[S3 inventory]
    C --> F[FinOps and governance analysis]
    F --> J[JSON and CSV reports]
    J --> D[Private encrypted S3 report bucket]
    L --> W[CloudWatch Logs]
    T[Terraform] -. provisions .-> L
    T -. provisions .-> S
    T -. provisions .-> D
```

### Technology mapping

| Capability | Technology | Status |
|---|---|---|
| Resource discovery | Python 3.13, boto3 | EC2/EBS implemented |
| Identity | AWS credential chain, STS, IAM | Local execution |
| Governance | Required tag evaluation | Implemented |
| Cost analysis | Configurable EBS storage rates | Implemented, estimates only |
| Database and object storage discovery | RDS, S3 | Planned |
| Reporting | Console JSON, summary metrics | Implemented |
| Persistent reporting | JSON, CSV, S3 | Planned |
| Scheduling and execution | EventBridge, Lambda | Planned |
| Monitoring | Python logging, CloudWatch | Local logging implemented; CloudWatch planned |
| Infrastructure as code | Terraform | Planned |
| Quality and automation | Ruff, pytest, GitHub Actions | Local linting; tests and CI planned |

## Inventory scope and configuration

| Resource | Collected metadata and findings | Status |
|---|---|---|
| EC2 | Instance ID, type, state, IP addresses, VPC, subnet, launch time, tags; stopped instances | Implemented |
| EBS | Volume ID, type, capacity, IOPS, throughput, encryption, KMS key, snapshot, attachments, tags; unattached and gp2 volumes | Implemented |
| RDS | Engine, version, class, Multi-AZ, encryption, public access, backup retention | Planned |
| S3 | Bucket metadata, encryption, public access, versioning and tags | Planned |

Primary region: `us-east-1`. Multi-region inventory is planned. The current configuration reads `AWS_DEFAULT_REGION` when set.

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
│   ├── lambda_handler.py   # Planned
│   ├── collectors/
│   │   ├── __init__.py
│   │   ├── ec2.py
│   │   ├── ebs.py
│   │   ├── rds.py          # Planned
│   │   └── s3.py           # Planned
│   └── utils/
│       ├── __init__.py
│       ├── tagging.py
│       ├── pricing.py
│       └── reporting.py    # Planned
├── terraform/
│   ├── modules/
│   └── environments/dev/
├── tests/
├── reports/                # Generated reports; excluded from Git
├── scripts/
├── diagrams/
├── docs/
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
└── README.md
```

## Prerequisites

- AWS lab account and credentials authorized for read-only EC2 and EBS discovery.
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

The application prints JSON inventory and summary metrics for EC2 and EBS, including stopped instances, unattached and unencrypted volumes, total storage capacity, tag compliance and estimated storage costs.

### 3. Validate discovery

```powershell
aws ec2 describe-instances --region us-east-1 --query "Reservations[].Instances[].{ID:InstanceId,State:State.Name}" --output table
aws ec2 describe-volumes --region us-east-1 --query "Volumes[].{ID:VolumeId,Type:VolumeType,Size:Size,State:State,Encrypted:Encrypted}" --output table
python -m compileall src
python -m ruff check src
python -m ruff format --check src
```

Compare resource counts and findings against the AWS CLI. An empty inventory is valid when no resources exist in the selected region.

### 4. Extend inventory and reporting (planned)

Implement RDS and S3 collectors, consolidate FinOps findings, add CSV and JSON file output, and discover enabled AWS regions. Preserve explicit error handling so failed discovery is not mistaken for an empty inventory.

### 5. Deploy serverless infrastructure (planned)

Use Terraform to provision a Lambda function, least-privilege execution role, encrypted private S3 report bucket, CloudWatch logging and an EventBridge schedule. Validate manually before enabling scheduled execution. Deployment commands will be added when the Terraform roots are implemented.

### 6. Configure CI/CD (planned)

```mermaid
flowchart LR
    A[Pull request] --> B[Ruff and syntax checks]
    B --> C[pytest]
    C --> D[Terraform validation and plan]
    D --> E[Review and approval]
    E --> F[OIDC authentication and deployment]
    F --> G[Acceptance tests]
```

Use short-lived OIDC credentials, reviewed deployment plans and scoped IAM permissions. Pin action versions and never commit credentials, Terraform state, saved plans or live inventory reports.

## RDS inventory and database governance

The Amazon RDS inventory collector provides read-only discovery and configuration analysis of database instances across the configured AWS region.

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
## Security baseline

| Control | Current or target behavior |
|---|---|
| Identity | Read-only discovery; least-privilege IAM |
| Encryption | Detect unencrypted EBS volumes; encrypted report storage planned |
| Governance | Evaluate required tags and report findings |
| Remediation | No automatic resource deletion or modification |
| Data protection | Keep live inventory and credentials out of Git |
| Monitoring | Local application logging; CloudWatch planned |
| CI/CD | OIDC and automated validation planned |

### Current discovery permissions

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "EC2AndEBSInventoryReadOnly",
      "Effect": "Allow",
      "Action": ["ec2:DescribeInstances", "ec2:DescribeVolumes"],
      "Resource": "*"
    }
  ]
}
```

The application also calls STS GetCallerIdentity, which does not require an explicit allow. Future collectors and report delivery will require additional narrowly scoped permissions.

## Acceptance criteria

- [x] Local Python environment and repository configured (reported).
- [x] EC2 and EBS collectors implemented and locally validated (reported).
- [x] Tagging and storage pricing utilities implemented (reported).
- [x] Combined inventory and summary output validated (reported).
- [ ] RDS and S3 discovery validated.
- [ ] JSON and CSV report files generated and checked.
- [ ] Multi-region discovery and error handling validated.
- [ ] Lambda deployment and private S3 report delivery verified.
- [ ] EventBridge scheduled invocation verified.
- [ ] Unit tests and GitHub Actions pipeline executed successfully.
- [ ] IAM permissions, report protection and cleanup verified.

## Cost management

The current local collector does not provision AWS infrastructure. Existing resources continue to incur their normal charges. EBS estimates use configurable illustrative `us-east-1` storage rates, not live billing data.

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

Local inventory execution requires no cloud resource cleanup. Do not delete inventoried resources as part of project cleanup. Remove generated local reports securely when no longer needed.

After serverless deployment is implemented, disable the schedule and review a Terraform destruction plan for project-owned resources only. Preserve required reports and state until dependent infrastructure is removed. Verify billing after cleanup.

## Implementation roadmap

- [x] Phase 1 — Local development environment
- [x] Phase 2 — Project directory structure
- [x] Phase 3 — EC2 inventory collector
- [x] Phase 4 — EBS inventory collector
- [x] Phase 5 — RDS inventory collector
- [ ] Phase 6 — S3 inventory collector
- [ ] Phase 7 — FinOps and tagging analysis
- [ ] Phase 8 — CSV and JSON reporting
- [ ] Phase 9 — Multi-region inventory
- [ ] Phase 10 — Lambda handler
- [ ] Phase 11 — Terraform infrastructure
- [ ] Phase 12 — AWS deployment
- [ ] Phase 13 — EventBridge scheduling
- [ ] Phase 14 — Automated unit testing
- [ ] Phase 15 — GitHub Actions
- [ ] Phase 16 — Deployment validation
- [ ] Phase 17 — Final documentation

Future enhancements: AWS Organizations cross-account discovery, dynamic pricing, Cost Explorer integration, historical inventory comparison and dashboards.

## AWS inventory implementation progress

Development milestone: **4 of 17 phases (24%)**, based on reported completion. This is not a measure of production readiness or deployed infrastructure.

### Current implementation

| Component | Status |
|---|---|
| EC2 collector | Implemented |
| EBS collector | Implemented |
| Required tag evaluation | Implemented |
| EBS storage cost estimation | Implemented; illustrative rates |
| Combined console inventory | Implemented |
| RDS and S3 collectors | Pending |
| Scheduled cloud execution | Pending |

### Deployment readiness

- Local EC2 and EBS validation is reported complete; results have not been independently verified.
- RDS, S3, persistent reporting and multi-region discovery remain pending.
- Terraform infrastructure, Lambda execution, scheduling and CI/CD are not yet implemented or deployed.
- Validate permissions and report data protection before deploying.

**Last updated:** December 12, 2026.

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
