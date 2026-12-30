# Phase 15.11 — Controlled Terraform planning and security acceptance

**Project:** BLACK ARROW | GRIDHACKER AI
**Evidence date:** December 29, 2026 (America/Chicago; final CI execution December 30 UTC)
**Scope:** Authorized personal AWS development lab. Technical acceptance complete; publication of this record closes Phase 15.11. No CI apply capability is enabled.

## Architecture and scope

Manual `terraform-plan.yml` dispatches on protected `main` use the `dev-plan` environment, exact OIDC role/session verification, a 900-second STS session, Terraform 1.17.3 and the committed AWS provider 6.75.0 lockfile. The workflow uses shared development concurrency, native S3 state locking, private temporary files and sanitized summaries. It retrieves the deployed Lambda ZIP, verifies its SHA-256 against AWS and Terraform state, and plans with `scheduler_enabled=false`. The downloaded archive is not executed. CI-built packages are separately validated and are not assumed byte-identical to the deployed ZIP.

The restricted planning role permits the development state read, lockfile management, scoped resource metadata inspection and report bucket listing. It explicitly denies application state overwrite/deletion and access to administrative state objects. It does not grant infrastructure mutation, report object reads, Lambda invocation or queue consumption. The apply role was validated for authentication only; no deployment permissions have been granted in this phase. State key separation alone is not an access boundary.

## Implementation and evidence

| Checkpoint | Evidence |
|---|---|
| A — Resource assessment | 26 managed application resources; five data sources |
| B/C — Restricted policy and deployment | One inline planning policy added; initial custom simulation 32/32; Access Analyzer zero findings; OIDC root zero-change plan |
| D — Controlled plan workflow | [PR #4](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/pull/4) merged; protected-main-only manual dispatch |
| E — Package integrity | Deployed ZIP, AWS Lambda code hash and recorded Terraform hash matched |
| F — Cross-platform baseline | [PR #5](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/pull/5) diagnostics; [PR #6](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/pull/6) portability corrections |
| G — Live isolation | [PR #7](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/pull/7) merged at `3fa31ba`; nine live checks and 13 deployed-role simulations passed |

### Cross-platform reconciliation

| Authenticated run | Proposed changes | Managed drift entries |
|---|---:|---:|
| [52639294501](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/actions/runs/52639294501) | 2 | 4 |
| [52644181645](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/actions/runs/52644181645) | 2 | 4 |
| [52652394134](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/actions/runs/52652394134) | 0 | 0 |

Windows absolute paths and CRLF Scheduler JSON differed from Linux. A relative Lambda package path and a targeted Git LF rule resolved those differences. The reviewed one-time human-authorized migration applied 0 additions, 2 in-place updates and 0 deletions. The Lambda ZIP hash was unchanged, the six Scheduler JSON fields were preserved, and the permanent schedule remained disabled. Four refreshed parent IAM/SQS policy attributes matched standalone no-op policies; subsequent Linux planning reported zero drift. Both Windows and Linux returned Terraform exit code 0 after the migration. CI did not apply or publish raw plan/state artifacts.

## Live authorization and state integrity

[Run 52654919054](https://github.com/BlackArrowCloud2027/blackarrow-inventory-project/actions/runs/52654919054), job `162948993603`, completed successfully on commit `3fa31ba198fa2e447e8e77ecb9528eec25cec691`. PR #7 passed 20 checks; all three post-merge CI workflows passed. The live job completed in 31 seconds.

| Live check | Observed result |
|---|---|
| Development state read and initial lock absence | PASS |
| Report bucket listing; existing object identified | PASS |
| Administrative state HeadObject | Denied (403); PASS |
| Existing report object HeadObject | Denied (403); PASS |
| IAM ListRoles | Denied; PASS |
| CloudWatch log group discovery in us-east-1 | Allowed; PASS |
| CloudWatch log group discovery in us-west-2 | Denied; PASS |
| State bytes, lineage, serial and S3 object version; final lock absence | Unchanged; PASS |
| Zero-change baseline | PASS |

Administrative state existence was independently checked with an authorized human session before dispatch. The report object was selected from a live list of nonempty objects. HeadObject probes test the GetObject authorization boundary without downloading these restricted objects. A 403 alone is not proof of existence. State integrity is compared at the beginning and end of the observation window; lock absence is verified at both endpoints, not continuously.

To reproduce on reviewed `main`, first ensure the authorized lab contains the expected administrative state and a nonempty report, avoid concurrent local infrastructure operations, and keep debug logging disabled:

```powershell
gh workflow run terraform-plan.yml --ref main -f isolation_checks=true
```

Use the run ID returned by dispatch to inspect the sanitized job summary. Ordinary dispatch defaults to isolation checks disabled. No raw state, plan, credentials, presigned URLs or report object names should be published.

## Deployed-role mutation simulation

An authorized local lab identity ran `aws iam simulate-principal-policy` against the deployed planning role. The first run matched all 13 decisions but only 7 strict context checks passed. Supplying `s3:prefix` alongside `aws:RequestedRegion` and `aws:SecureTransport` resolved the missing context; the final run reported 13/13 passed with no missing context values.

| Simulated action and target | Expected and observed |
|---|---|
| s3:GetObject — development state | allowed |
| s3:GetObject — lock | allowed |
| s3:PutObject — lock | allowed |
| s3:DeleteObject — lock | allowed |
| s3:PutObject — development state | explicitDeny |
| s3:DeleteObject — development state | explicitDeny |
| s3:DeleteObjectVersion — development state | explicitDeny |
| lambda:InvokeFunction — inventory function | implicitDeny |
| lambda:UpdateFunctionCode — inventory function | implicitDeny |
| scheduler:UpdateSchedule — daily schedule | implicitDeny |
| sqs:ReceiveMessage — Lambda failure queue | implicitDeny |
| sqs:DeleteMessage — Lambda failure queue | implicitDeny |
| iam:PassRole — Lambda execution role | implicitDeny |

**Acceptance evidence: 9/9 live checks and 13/13 simulation cases.** These are 22 checks across two different validation methods, not 22 live tests. The earlier 32 custom-policy simulations are separate historical evidence, not included in this total. No mutation probes were executed against live infrastructure. The simulator's synthetic context and coverage do not establish all effective permissions under all resource policies, SCPs, session policies or request contexts. The planning role can read sensitive development state and Lambda code, list report object names, and write/delete its exact lockfile; it must not be treated as an unprivileged identity. The tested regional restriction concerns log group discovery, not every AWS API.

## Operational status and next phase

- Last recorded managed resources: 35 (6 bootstrap, 26 application, 3 OIDC administration); no new resource count from this test.
- Latest verified application baseline: zero proposed changes and zero detected drift.
- Daily EventBridge schedule: disabled. No additional Lambda invocation or infrastructure apply was performed in the isolation workflow.
- The documentation PR closes Phase 15.11 after review and merge. Phase 15.12 will design a controlled deployment approval path, including an immutable reviewed plan and package, private encrypted evidence storage, scoped apply permissions, explicit approval and stale-plan handling. Existing solo self-review is not independent separation of duties.
- Phase 15.13 pipeline acceptance/failure testing, Phase 15.14 publication, and Phases 16–17 operational/architecture work remain pending. AI phases 18–23 remain conceptual.

This is a lab acceptance record, not a production certification or exhaustive security audit.
