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

> > **Project status (December 12, 2026):** Local development through the EC2, EBS, RDS and S3 inventory collectors is complete. The application provides read-only AWS resource discovery, resource tagging evaluation, security configuration analysis, estimated EBS storage costs and S3 storage governance findings. Centralized FinOps analysis, structured reporting, multi-region inventory, automated testing and serverless deployment remain planned. This is a personal lab, not a production-certified environment.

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
    A[Local Python Inventory Engine] --> B[Boto3 AWS Session]
    B --> C[EC2 Collector]
    B --> D[EBS Collector]
    B --> E[RDS Collector]
    B --> F[S3 Collector]
    C --> G[Combined Resource Inventory]
    D --> G
    E --> G
    F --> G
    G --> H[Tagging and Governance Analysis]
    G --> I[FinOps Findings]
    H --> J[JSON Console Output]
    I --> J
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
| Centralized FinOps analysis | Python analysis engine | Planned |
| Structured reporting | JSON and CSV files | Planned |
| Multi-region discovery | Boto3 regional sessions | Planned |
| Serverless execution | AWS Lambda | Planned |
| Scheduled automation | Amazon EventBridge | Planned |
| Report storage | Amazon S3 | Planned |
| Infrastructure as code | Terraform | Planned |
| Identity and access | AWS IAM execution role | Planned |
| Monitoring | Amazon CloudWatch | Planned |
| Automated testing | Pytest and Moto | Planned |
| CI/CD automation | GitHub Actions | Planned |
| Version control | Git and GitHub | Implemented |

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

## Required IAM permissions

The inventory application requires read-only AWS API permissions to discover resources and evaluate their configuration.

### EC2 and EBS

| IAM permission | Purpose |
|---|---|
| `ec2:DescribeInstances` | Discover EC2 instances and configuration |
| `ec2:DescribeVolumes` | Discover EBS volumes and storage configuration |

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

A dedicated least-privilege Lambda execution role will be provisioned using Terraform during the infrastructure implementation phase. Future report-writing permissions will be restricted to the designated reporting bucket and object prefix.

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
- [ ] Multi-region resource discovery validated.
- [ ] Account-wide S3 discovery executed without regional duplication.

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
- [ ] Centralized compliance scoring implemented.

### FinOps and cost optimization

- [x] Stopped EC2 instance identification implemented.
- [x] Unattached EBS volume identification implemented.
- [x] EBS gp2 to gp3 migration review implemented.
- [x] Estimated monthly EBS storage cost calculation implemented.
- [x] Estimated annual unattached EBS storage cost calculation implemented.
- [x] Stopped RDS instance identification implemented.
- [x] S3 lifecycle governance review implemented.
- [ ] Centralized FinOps analysis implemented.
- [ ] Finding severity classifications implemented.
- [ ] Resource ownership and cost-center summaries generated.
- [ ] Prioritized cost optimization recommendations generated.

### Automation and reporting

- [ ] JSON report generation implemented.
- [ ] CSV report generation implemented.
- [ ] Executive summary reporting implemented.
- [ ] AWS Lambda handler implemented.
- [ ] Terraform infrastructure deployed.
- [ ] Encrypted S3 report storage configured.
- [ ] EventBridge scheduled execution configured.
- [ ] CloudWatch execution monitoring validated.

### Testing and CI/CD

- [x] Python compilation validation completed.
- [x] Ruff code quality validation completed.
- [ ] Automated unit tests implemented.
- [ ] Mocked AWS API tests implemented.
- [ ] GitHub Actions validation pipeline implemented.
- [ ] End-to-end serverless execution validated.
- [ ] Final architecture documentation completed.
- [ ] Actual deployment costs and cleanup results documented.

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
- [x] Phase 6 — S3 inventory collector
- [ ] Phase 7 — Centralized FinOps and tagging analysis
- [ ] Phase 8 — CSV and JSON reporting
- [ ] Phase 9 — Multi-region inventory
- [ ] Phase 10 — AWS Lambda handler
- [ ] Phase 11 — Terraform infrastructure
- [ ] Phase 12 — AWS deployment
- [ ] Phase 13 — EventBridge scheduled automation
- [ ] Phase 14 — Automated unit testing
- [ ] Phase 15 — GitHub Actions CI/CD pipeline
- [ ] Phase 16 — Deployment validation
- [ ] Phase 17 — Final architecture documentation and portfolio evidence

Future enhancements: multi-account inventory, AWS Organizations integration, AWS Cost Explorer integration, AWS Pricing API integration, RDS cluster-level governance, S3 Storage Lens integration, automated notifications and centralized FinOps dashboards.

## Implementation progress

Development milestone: **6 of 17 implementation phases completed (35%)**. This represents development phase completion, not production readiness or deployed infrastructure.

![Implementation Progress](https://img.shields.io/badge/Implementation%20Progress-35%25-FF1A1A?style=for-the-badge)
![Collectors](https://img.shields.io/badge/Collectors-4%20of%204-success?style=for-the-badge)
![Deployment](https://img.shields.io/badge/Deployment-Pending-yellow?style=for-the-badge)

### Resource collector implementation

| AWS service | Collector | Discovery scope | Status |
|---|---|---|---|
| Amazon EC2 | `src/collectors/ec2.py` | Regional | Implemented |
| Amazon EBS | `src/collectors/ebs.py` | Regional | Implemented |
| Amazon RDS | `src/collectors/rds.py` | Regional | Implemented |
| Amazon S3 | `src/collectors/s3.py` | Account-wide | Implemented |

### Deployment readiness

- Local Python inventory application implemented.
- EC2, EBS, RDS and S3 collectors integrated.
- Resource tagging and configuration findings generated.
- Estimated EBS storage cost calculations implemented.
- Centralized FinOps analysis remains pending.
- Structured report generation remains pending.
- Multi-region orchestration remains pending.
- Terraform infrastructure and serverless deployment remain pending.
- Automated testing and CI/CD remain pending.

**Last updated:** December 12, 2026.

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
