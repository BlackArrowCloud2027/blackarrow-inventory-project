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