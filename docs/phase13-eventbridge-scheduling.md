# Phase 13 — EventBridge Scheduled Inventory Automation

## Overview

Phase 13 extends the Black Arrow AWS Inventory Platform with
EventBridge Scheduler, enabling automated multi-region inventory
collection and governance reporting.

## Architecture

- Amazon EventBridge Scheduler
- Dedicated schedule group
- Least-privilege Scheduler execution role
- AWS Lambda running Python 3.13
- Amazon S3 encrypted report storage
- Amazon CloudWatch operational monitoring
- Separate SQS delivery and execution failure queues
- Terraform-managed infrastructure

## Schedule Configuration

| Setting | Value |
|---|---|
| Schedule expression | cron(0 6 * * ? *) |
| Time zone | America/Chicago |
| Frequency | Daily |
| Scheduled time | 6:00 AM Central |
| Flexible time window | OFF |
| Permanent schedule state | DISABLED |
| Scheduler delivery retries | 2 |
| Scheduler maximum event age | 3600 seconds |
| Lambda function-error retries | 2 |
| Lambda maximum event age | 3600 seconds |
| Failure queue retention | 14 days |
| Failure queue encryption | SSE-SQS |

## Security Controls

- Scheduler trust restricted to the authorized AWS account
  and designated schedule group.
- Lambda invocation permission scoped to the inventory function.
- Scheduler SQS publication scoped to the delivery failure queue.
- Lambda SQS publication scoped to the execution failure queue.
- Both SQS queues deny insecure transport.
- No public queue access grants.
- No attached IAM managed policies on either execution role.
- Existing read-only inventory discovery permissions preserved.
- Existing S3 publication and CloudWatch permissions preserved.
- Daily schedule disabled by default.

## Deployment Results

Deployment date: December 25, 2026.

| Metric | Result |
|---|---:|
| Resources added | 10 |
| Existing resources changed | 0 |
| Resources destroyed | 0 |
| Application resources | 26 |
| Bootstrap resources | 6 |
| Total Terraform-managed resources | 32 |

## Validation Results

| Validation | Result |
|---|---|
| Python unit tests | 76 passed |
| Lambda and S3 security checks | 22 passed |
| Scheduler configuration checks | 24 passed |
| Terraform validation | Passed |
| Python linting and formatting | Passed |
| Infrastructure drift | None detected |

## Scheduled Integration Test

A temporary one-time EventBridge schedule was created on
December 25, 2026, for execution at 23:42 UTC.

The temporary schedule was configured for automatic deletion.
The permanent daily schedule remained disabled.

### Execution Results

| Metric | Result |
|---|---:|
| Observed Scheduler invocation attempts | 1 |
| Observed Lambda invocations | 1 |
| Configured regions scanned | 3 |
| Successful collector scans | 10 |
| Failed collector scans | 0 |
| Published reports | 11 |
| Encrypted S3 objects including manifest | 12 |
| Published data | 102488 bytes |
| Lambda duration | 7001.73 ms |
| Billed duration | 7798 ms |
| Allocated memory | 512 MB |
| Maximum memory used | 130 MB |
| Inventory status | SUCCESS |
| Manifest status | COMPLETE |
| Temporary schedule removed | Yes |
| Permanent schedule state | DISABLED |

## Operational Verification Utilities

- scripts/verify_deployment_security.ps1
- scripts/verify_inventory_scheduler.ps1
- scripts/start_inventory_scheduler_test.ps1
- scripts/verify_inventory_scheduler_execution.ps1
- scripts/diagnose_inventory_scheduler_execution.ps1

These utilities support account validation, security verification,
controlled scheduled execution, diagnostics and report validation.

The test creation utility requires explicit user authorization.

## Verification Issue and Resolution

The initial execution verifier expected ten successful collector
completion messages in CloudWatch.

The application completion message was present, but individual
collector completion messages were not observed.

Diagnostic verification confirmed successful inventory execution
using the published completion manifest and scan coverage report.

The execution verifier was revised to validate the exact collector
scope and successful scan records using the S3 coverage reports.

No application code, Lambda package, IAM or Terraform changes
were required to resolve this verification issue.

## Operational Limitations

- Asynchronous invocation can result in duplicate execution.
- Failure destination configuration was verified, but deliberate
  failure delivery testing was not performed.
- Queue message counts are approximate.
- Missing CloudWatch metric datapoints are not measured zeros.
- Execution correlation is based on an isolated test window.
- The initial observation ended before the full retry window elapsed.
- PARTIAL inventory results do not automatically trigger the
  Lambda asynchronous failure destination.
- Existing CloudWatch alarms have no notification actions configured.
- Automatic failure replay is not implemented.

## Drift Verification

A post-execution Terraform plan returned detailed exit code 0.

No infrastructure changes were proposed.

The permanent daily schedule remained disabled, and the
development environment contained 26 managed resources.

## Security and Evidence Handling

Terraform state, saved plans, AWS account identifiers, bucket
identifiers, raw inventory reports and local execution evidence
must not be published to the repository.

Only sanitized results and reproducible verification procedures
are included in project documentation.

## Phase Outcome

The Black Arrow AWS Inventory Platform has demonstrated successful
automated inventory execution through EventBridge Scheduler.

Recurring execution remains disabled pending explicit authorization.

Future phases will expand automated testing, CI/CD integration,
deployment validation and architecture documentation.
