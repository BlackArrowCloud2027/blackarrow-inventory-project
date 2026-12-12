<div align="center">
  <img src="assets/branding/black-arrow-banner.png" alt="Black Arrow Cloud Technology" width="610" />
  <h1>AWS Resource Inventory &amp; FinOps Automation</h1>
  <p><strong>Black Arrow Cloud Computing | Build • Secure • Optimize</strong></p>
  <img src="https://img.shields.io/badge/AWS-Inventory-FF9900?style=for-the-badge" alt="AWS" />
  <img src="https://img.shields.io/badge/Python-3.13-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.13" />
  <img src="https://img.shields.io/badge/Boto3-AWS_SDK-FF9900?style=for-the-badge" alt="Boto3" />
  <img src="https://img.shields.io/badge/Status-In_Development-FF1A1A?style=for-the-badge" alt="In development" />
</div>

## <img src="assets/branding/icons/cloud.png" width="28" alt="" /> Project overview

A Python-based AWS resource discovery and FinOps automation project designed to improve infrastructure visibility, identify cost optimization opportunities, and evaluate resource governance. The current implementation inventories EC2 instances and EBS volumes in a single AWS region using read-only API calls.

## Architecture

```mermaid
flowchart TD
    A[Python main.py] --> B[Boto3 session]
    B --> C[EC2 collector]
    B --> D[EBS collector]
    C --> E[Tag compliance]
    D --> E
    D --> F[Storage pricing estimates]
    E --> G[Combined inventory and summary]
    F --> G
```

The diagram represents the current local execution model. Lambda, scheduled execution, S3 report storage and Terraform deployment are planned extensions.

## Resource inventory

| Resource | Current capabilities | Status |
|---|---|---|
| EC2 | Instance discovery, state, networking metadata, stopped-instance findings and tagging | Implemented |
| EBS | Volume discovery, attachments, encryption, capacity, performance metadata and storage cost estimates | Implemented |
| RDS | Database inventory and governance checks | Planned |
| S3 | Bucket inventory and governance checks | Planned |

## EBS Volume Inventory and FinOps Analysis

The EBS inventory collector discovers Amazon Elastic Block Store volumes and evaluates storage utilization, encryption, resource tagging, and estimated storage costs.

### Implemented Features

- EBS volume discovery using boto3 pagination
- Unattached volume detection
- Volume encryption compliance evaluation
- Storage capacity reporting
- Volume type identification
- IOPS and throughput inventory
- Attached EC2 instance identification
- gp2 to gp3 migration opportunity identification
- Estimated monthly and annual storage cost analysis
- Required resource tagging evaluation
- Combined EC2 and EBS inventory reporting

### FinOps Capabilities

The application identifies potentially unnecessary storage resources and calculates estimated recurring storage charges associated with unattached EBS volumes.

Pricing estimates are based on configurable regional storage rates and do not represent actual AWS billing data. Additional IOPS, throughput, snapshots, and other charges are excluded.

### Security Capabilities

- Unencrypted EBS volume detection
- Resource tagging compliance evaluation
- Read-only AWS resource discovery
- No automated resource modification or deletion

### Execute the Inventory

```powershell
python -m src.main
```

### Required IAM Permissions

- ec2:DescribeInstances
- ec2:DescribeVolumes

## <img src="assets/branding/icons/security.png" width="28" alt="" /> Security and governance

Required tags: `Name`, `Environment`, `Owner`, `CostCenter`. Missing or blank values are flagged. Findings are advisory; no resources are modified or deleted. Review all findings before taking remediation actions.

Use an authorized AWS CLI profile or other supported credential provider. Never commit credentials, local inventory reports or Terraform state.

## <img src="assets/branding/icons/automation.png" width="28" alt="" /> Local setup

Prerequisites: Python 3.13, Git, AWS CLI and authorized AWS credentials.

```powershell
git clone https://github.com/BlackArrowCloud2027/blackarrow-inventory-project.git
cd blackarrow-inventory-project
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
aws sts get-caller-identity
$env:AWS_DEFAULT_REGION = "us-east-1"
python -m src.main
```

### Validation

```powershell
python -m compileall src
python -m ruff check src
aws ec2 describe-volumes --region us-east-1 --output table
```

## Repository structure

```text
assets/branding/       Company artwork and icons
src/main.py            Inventory orchestration
src/config.py          Configuration and pricing assumptions
src/collectors/ec2.py  EC2 discovery
src/collectors/ebs.py  EBS discovery
src/utils/tagging.py   Tag compliance
src/utils/pricing.py   Storage cost estimates
requirements.txt       Runtime dependencies
requirements-dev.txt   Development dependencies
README.md              Project documentation
```

## <img src="assets/branding/icons/devops.png" width="28" alt="" /> Development roadmap

- [x] Local development environment and repository structure
- [x] EC2 inventory collector
- [x] EBS inventory collector and storage cost estimates
- [ ] RDS inventory collector
- [ ] S3 inventory collector
- [ ] Expanded FinOps and tagging analysis
- [ ] CSV and JSON reports
- [ ] Multi-region inventory
- [ ] Lambda handler
- [ ] Terraform infrastructure and AWS deployment
- [ ] EventBridge scheduling
- [ ] Automated unit testing
- [ ] GitHub Actions CI/CD
- [ ] Deployment validation and final documentation

Planned stack: Terraform, AWS Lambda, Amazon EventBridge, Amazon S3, CloudWatch, pytest and GitHub Actions. These components are not yet deployed.

---

<div align="center">
  <img src="assets/branding/black-arrow-logo.png" width="75" alt="Black Arrow emblem" />
  <p><strong>Black Arrow Cloud Computing</strong></p>
  <p>Infrastructure that never sleeps.</p>
</div>
