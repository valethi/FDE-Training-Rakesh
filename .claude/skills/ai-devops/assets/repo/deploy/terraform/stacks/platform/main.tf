# Implements: T-041, T-042, T-043, T-044, T-045, T-047, ADR-10
# One environment's platform: KMS, network, EKS, ECR, and per app its bucket, optional database,
# workload identity and observability. Every environment root (deploy/<env>/terraform) calls this
# stack with its own tfvars, so environments differ only in values, never in code.
locals {
  name = "${var.name_prefix}-${var.env}"
}

module "kms" {
  source = "../../modules/kms"
  name   = local.name
}

module "network" {
  source                 = "../../modules/network"
  name                   = local.name
  cidr                   = var.vpc_cidr
  azs                    = var.azs
  single_nat_gateway     = var.single_nat_gateway
  enable_egress_firewall = var.enable_egress_firewall
  egress_allowed_domains = var.egress_allowed_domains
  kms_key_arn            = module.kms.key_arn
}

module "eks" {
  source              = "../../modules/eks"
  name                = local.name
  kubernetes_version  = var.kubernetes_version
  vpc_id              = module.network.vpc_id
  vpc_cidr            = var.vpc_cidr
  subnet_ids          = module.network.app_subnet_ids
  kms_key_arn         = module.kms.key_arn
  node_instance_types = var.node_instance_types
  node_min            = var.node_min
  node_max            = var.node_max
  node_desired        = var.node_min
  admin_role_arns     = var.admin_role_arns
  viewer_role_arns    = var.viewer_role_arns
}

module "ecr" {
  count                              = var.ecr.mode == "none" ? 0 : 1
  source                             = "../../modules/ecr"
  repositories                       = keys(var.apps)
  kms_key_arn                        = module.kms.key_arn
  replicate_to_registry_ids          = var.ecr.mode == "owner" ? var.ecr.replicate_to_accounts : []
  allow_replication_from_account_ids = var.ecr.mode == "replica" ? var.ecr.replicate_from : []
}

module "github_oidc" {
  source              = "../../modules/github-oidc"
  github_repository   = var.github_repository
  env                 = var.env
  create_provider     = var.create_github_oidc_provider
  ecr_repository_arns = var.ecr.mode == "owner" ? module.ecr[0].repository_arns : []
  state_bucket_arn    = var.state_bucket_arn
  kms_key_arn         = module.kms.key_arn
}

module "storage" {
  for_each         = var.apps
  source           = "../../modules/storage"
  bucket_name      = "${local.name}-${each.value.bucket_suffix}"
  kms_key_arn      = module.kms.key_arn
  object_lock_days = each.value.object_lock_days
  expire_days      = each.value.expire_days
}

module "database" {
  for_each       = { for k, v in var.apps : k => v if v.database != null }
  source         = "../../modules/database"
  name           = "${local.name}-${each.key}"
  db_name        = replace(each.key, "-", "_")
  vpc_id         = module.network.vpc_id
  subnet_ids     = module.network.database_subnet_ids
  allowed_cidrs  = module.network.app_subnet_cidrs
  kms_key_arn    = module.kms.key_arn
  instance_class = each.value.database.instance_class
  multi_az       = each.value.database.multi_az
}

module "workload_identity" {
  for_each       = var.apps
  source         = "../../modules/workload-identity"
  cluster_name   = module.eks.cluster_name
  app            = each.key
  env            = var.env
  kms_key_arn    = module.kms.key_arn
  bucket_arn     = module.storage[each.key].bucket_arn
  read_prefixes  = each.value.read_prefixes
  write_prefixes = each.value.write_prefixes
  secret_names   = [for s in each.value.secrets : "${var.env}/${each.key}/${s}"]
  db_resource_id = contains(keys(module.database), each.key) ? module.database[each.key].resource_id : ""
}

module "observability" {
  source             = "../../modules/observability"
  name               = local.name
  cluster_name       = module.eks.cluster_name
  kms_key_arn        = module.kms.key_arn
  alarm_emails       = var.alarm_emails
  log_retention_days = var.log_retention_days
  trail_bucket_name  = "${local.name}-cloudtrail"
}

module "app_alarms" {
  for_each              = { for k, v in var.apps : k => v.llm_alarms if v.llm_alarms != null }
  source                = "../../modules/app-alarms"
  name                  = "${local.name}-${each.key}"
  app                   = each.key
  log_group_name        = module.observability.application_log_group
  alarm_topic_arn       = module.observability.alarm_topic_arn
  event                 = each.value.event
  daily_cost_budget_usd = each.value.daily_cost_budget_usd
}
