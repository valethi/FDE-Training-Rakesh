terraform {
  backend "s3" {
    bucket       = "__PREFIX__-tfstate-__PROD_ACCOUNT__" # created by deploy/terraform/bootstrap
    key          = "pre-prod/platform.tfstate"
    region       = "__REGION__"
    encrypt      = true
    use_lockfile = true # S3 native state locking
  }
}
