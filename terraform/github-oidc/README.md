# GRIDHACKER AI | GitHub Actions OIDC identity infrastructure

**Status:** Phase 15.11 technical acceptance complete — December 29, 2026 (Central time). Restricted planning permissions are deployed and live planning and selected isolation checks have passed. CI apply remains disabled.

This separate Terraform administration root manages two GitHub OIDC IAM roles and one restricted inline planning policy. The pre-existing account-wide GitHub OIDC provider is read as a data source; it is not created, imported or changed.

## Identity and environment controls

| Role | GitHub environment | Last verified permissions |
|---|---|---|
| `blackarrow-github-terraform-plan-role` | `dev-plan` | One inline policy: `blackarrow-terraform-plan-policy`; no attached managed policies |
| `blackarrow-github-terraform-apply-role` | `dev-apply` | Authentication only; no inline or attached managed policies |

The role trust policies require the verified immutable repository subject, the exact environment (`dev-plan` or `dev-apply`) and the STS audience. Both environments restrict deployment to the `main` branch. The apply environment requires manual reviewer approval with administrator bypass disabled. Self-review is allowed for this solo lab; it is not independent separation of duties.

Ordinary CI jobs must not receive OIDC token permissions. The environment subject does not encode the branch, so environment protections and reviewed workflow code are essential. Trust alone does not guarantee that other account resource policies grant no access; review those separately.

The role maximum session duration is one hour. The existing `aws-oidc-validation.yml` workflow requests a 900-second STS session. Both roles have successfully authenticated through that workflow, including the apply environment approval gate. Authentication validation does not execute Terraform or deploy application infrastructure.

## Restricted Terraform planning policy

`plan-policy.tf` defines the inline policy attached only to the planning role.

| Scope | Intended authorization |
|---|---|
| Development state object | Read; explicit deny of overwrite and deletion |
| Development `.tflock` object | Read, create and delete |
| State bucket listing | Restricted to configured application and workspace prefixes |
| OIDC administration state objects | Explicit deny of S3 access |
| Application IAM roles | Scoped configuration inspection |
| Inventory Lambda | Scoped configuration inspection |
| Report bucket | Bucket configuration inspection and object-name listing; no object-content permissions granted |
| CloudWatch alarms and log group tags | Scoped metadata inspection |
| CloudWatch log group discovery | Wildcard resource restricted to `us-east-1` |
| Scheduler and SQS failure queues | Scoped configuration inspection |
| Infrastructure deployment, IAM modifications, Lambda invocation and queue consumption | Not granted |

The planning role is not strictly read-only: Terraform requires lockfile management. Lockfile permissions do not permit writing the application state object. Configuration inspection can expose sensitive metadata, and Lambda `GetFunction` may expose a deployment-package download URL. Restrict output and access accordingly.

This is a restricted policy validated for the observed provider refresh, live authorization probes and simulated cases, not an established minimum permission set.

## State and administration

Keep this root under authorized local administrator control. The existing secured S3 state bucket contains separate state keys:

- Application: `inventory/dev/terraform.tfstate`
- OIDC administration: `security/github-oidc/terraform.tfstate`

A separate key is not an IAM security boundary by itself. The planning policy explicitly denies S3 access to OIDC administration state objects; live HeadObject denial was verified after independently confirming administrative state existence. Use the ignored `backend.local.tfbackend` configuration with the existing bucket and independently verified allowed account IDs. Do not copy application backend configuration wholesale. Preserve state encryption and native S3 lockfile settings.

### Required local variables

| Environment variable | Purpose |
|---|---|
| `TF_VAR_expected_account_id` | Independently verified authorized lab account |
| `TF_VAR_plan_state_bucket_name` | Exact existing Terraform state bucket |
| `TF_VAR_plan_report_bucket_name` | Exact deployed development report bucket |

Supply these values privately before any live plan. Verify AWS identity, bucket ownership and correspondence to the deployed application state. Do not commit actual values, credentials, raw policies, state, saved plans, plan JSON or live inventory reports. The ignored `build/` directory holds local verification utilities and sensitive planning evidence; it must not be published.

Terraform sensitive variable annotations do not guarantee that every derived value is hidden in plan output. Review live output locally and share only sanitized summaries.

## Static validation

The root provider lockfile is committed with signed AWS provider checksums for `windows_amd64` and `linux_amd64`. Keep the AWS provider pinned to 6.75.0.

From the repository root:

```powershell
terraform fmt -check -recursive terraform/github-oidc
```

For offline validation in a fresh checkout or isolated CI workspace:

```powershell
terraform "-chdir=terraform/github-oidc" init -backend=false -lockfile=readonly -input=false
terraform "-chdir=terraform/github-oidc" validate
```

The GitHub Terraform CI workflow includes this root in its static validation matrix. Static validation does not require cloud authentication and does not run a live plan or apply.

For live administration, use the reviewed remote backend configuration, the authorized human administrator session and the independently verified account guard. Do not apply unreviewed changes or grant CI access to administer this root.

## Phase 15.11C — deployment and validation evidence

| Check | Last verified result |
|---|---|
| Authorized account and bucket identity | Passed |
| Terraform formatting and configuration validation | Passed |
| IAM Access Analyzer policy validation | Zero findings |
| Custom policy simulation | 32/32 passed; exit code 0 |
| Saved plan and policy integrity | Passed |
| Reviewed Terraform plan | 1 addition, 0 changes, 0 deletions |
| IAM policy apply | 1 added, 0 changed, 0 destroyed |
| Planning role inline policy count | 1 |
| Apply role inline policy count | 0 |
| Attached managed policies | 0 for both roles |
| Post-deployment Terraform drift | No changes; exit code 0 |

The first simulation run reported missing condition context on 11 implicit-deny cases, despite returning the intended authorization decisions. The corrected verification utility supplied both policy condition keys while preserving case-specific overrides; all 32 simulations then passed with unchanged saved plan and policy hashes.

The root now manages three resources (two IAM roles and one inline policy) and contains two data sources (the existing OIDC provider and generated policy document). The last recorded infrastructure total across the bootstrap, application and OIDC roots is 35 managed resources, excluding data sources.

Simulation and static validation are not live authorization guarantees. The successful deployment and zero-drift assessment establish the recorded configuration, not the success of a GitHub-hosted Terraform plan.

## Phase 15.11D–G — controlled planning and isolation

The protected-main-only `terraform-plan.yml` workflow uses the restricted `dev-plan` role, verifies deployed ZIP integrity, locks development state and publishes sanitized results only. The final cross-platform baseline reported zero changes and zero drift. The opt-in isolation workflow passed nine live checks, and deployed-role policy simulation passed 13/13 cases. The state bytes, lineage, serial and S3 object version matched before and after the isolation window; the lock was absent at both endpoints. See [the security acceptance record](../../docs/phase15-11-plan-security-acceptance.md) for evidence and limitations.

## Next checkpoint — Phase 15.12

Design controlled deployment approval before granting apply permissions. Do not upload raw plans or state as public CI artifacts.

The apply role remains authentication-only; automated deployment is not enabled. The recurring inventory schedule remains disabled at its last verification. GRIDHACKER AI inference capabilities remain planned, not deployed.

---

**Black Arrow Cloud Technologies** — personal development laboratory, not a production-certified environment.
