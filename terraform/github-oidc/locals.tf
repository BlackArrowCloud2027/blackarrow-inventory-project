locals {
  github_subject_prefix = "repo:BlackArrowCloud2027@367120527/blackarrow-inventory-project@1494253194"

  roles = {
    plan = {
      name        = "blackarrow-github-terraform-plan-role"
      environment = "dev-plan"
    }
    apply = {
      name        = "blackarrow-github-terraform-apply-role"
      environment = "dev-apply"
    }
  }
}
