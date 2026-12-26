provider "aws" {
  region              = "us-east-1"
  allowed_account_ids = [var.expected_account_id]

  default_tags {
    tags = {
      Project     = "blackarrow-inventory"
      Environment = "dev"
      ManagedBy   = "Terraform"
      Owner       = "BlackArrowCloud"
      CostCenter  = "PersonalLab"
    }
  }
}
