output "ecr_push_role_arn" {
  value = length(aws_iam_role.ecr_push) > 0 ? aws_iam_role.ecr_push[0].arn : ""
}
output "tf_plan_role_arn" {
  value = aws_iam_role.tf_plan.arn
}
output "tf_apply_role_arn" {
  value = aws_iam_role.tf_apply.arn
}
