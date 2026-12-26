# GitHub Actions OIDC identity infrastructure

This separate Terraform root manages two authentication-only IAM roles for the Black Arrow inventory lab. The pre-existing account-wide GitHub OIDC provider is read as a data source; it is not created, imported or changed. The role trust policies require the verified immutable repository subject and exact environment (`dev-plan` or `dev-apply`) plus the STS audience. No identity-based permissions, policy attachments, access keys or deployment workflows are included.

Both environments must restrict deployment to the `main` branch. The apply environment requires a reviewer, with administrator bypass disabled. Self-review is allowed for the solo lab; this is not independent approval. Ordinary CI jobs must not receive OIDC token permissions. The environment subject does not encode the branch, so GitHub environment protections and reviewed workflow code are essential. Trust alone does not guarantee that other account resource policies grant no access; review those separately before any live testing.

## State and administration

Use the existing secured state bucket only after verifying that the identity state key `security/github-oidc/terraform.tfstate` is separate, unoccupied or intentionally managed, and inaccessible to future CI roles. Do not copy application backend configuration wholesale. Provide the bucket and independently verified allowed account IDs in an ignored local backend configuration during the separately reviewed initialization step. Keep this root under local administrator control. Do not publish state, plan files, account identifiers or private bucket names. A separate key is not an IAM security boundary by itself.

## Static validation only

From the repository root, generate signed provider checksums for `windows_amd64` and `linux_amd64`, then initialize with `-backend=false -lockfile=readonly` and run `terraform validate`. Commit the generated root lock file. Keep the AWS provider pinned to 6.75.0. This scaffold does not include a generated lock file. Do not run a live plan or apply until the backend and account guard are reviewed.

The role maximum session duration is one hour (IAM's minimum configurable maximum); a later authentication workflow should request a 900-second STS session. Role assumption and resource permissions require separate live verification. No resources have been deployed by creating these files.
