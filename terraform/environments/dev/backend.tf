terraform {
  backend "s3" {
    key          = "inventory/dev/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }
}