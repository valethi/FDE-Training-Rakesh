# pre-prod. TODO(platform): replace the placeholder account IDs, role ARNs and e-mail addresses.
region                      = "__REGION__"
account_id                  = "__PROD_ACCOUNT__"
env                         = "pre-prod"
name_prefix                 = "__PREFIX__"
github_repository           = "__GITHUB_REPOSITORY__"
kubernetes_version          = "1.34"
vpc_cidr                    = "10.30.0.0/16"
azs                         = ["__REGION__a", "__REGION__b"]
single_nat_gateway          = false
enable_egress_firewall      = true
egress_allowed_domains      = ["api.anthropic.com"]
node_instance_types         = ["m7i.large"]
node_min                    = 2
node_max                    = 4
admin_role_arns             = ["arn:aws:iam::__PROD_ACCOUNT__:role/aws-reserved/sso.amazonaws.com/AWSReservedSSO_PlatformAdmin_0000000000000000"]
viewer_role_arns            = []
ecr                         = { mode = "replica", replicate_from = ["__NONPROD_ACCOUNT__"] }
create_github_oidc_provider = true
state_bucket_arn            = "arn:aws:s3:::__PREFIX__-tfstate-__PROD_ACCOUNT__"
alarm_emails                = []
log_retention_days          = 400

apps = {
  # scaffold_delivery.py app adds one entry per app
}
