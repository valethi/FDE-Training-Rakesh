output "vpc_id" {
  description = "For the aws-load-balancer-controller add-on values."
  value       = module.network.vpc_id
}
output "cluster_name" {
  value = module.eks.cluster_name
}
output "app_subnet_cidrs" {
  description = "networkPolicy.ingressCidrs in deploy/<env>/apps/*/values.yaml."
  value       = module.network.app_subnet_cidrs
}
output "database_subnet_cidrs" {
  description = "networkPolicy.databaseCidrs in deploy/<env>/apps/*/values.yaml."
  value       = module.network.database_subnet_cidrs
}
output "ecr_repository_urls" {
  value = length(module.ecr) > 0 ? module.ecr[0].repository_urls : {}
}
output "github_role_arns" {
  description = "Set as GitHub environment variables AWS_ROLE_ECR_PUSH, AWS_ROLE_TF_PLAN, AWS_ROLE_TF_APPLY."
  value = {
    ecr_push = module.github_oidc.ecr_push_role_arn
    tf_plan  = module.github_oidc.tf_plan_role_arn
    tf_apply = module.github_oidc.tf_apply_role_arn
  }
}
output "workload_role_arns" {
  value = { for k, m in module.workload_identity : k => m.role_arn }
}
