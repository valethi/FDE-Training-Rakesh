variable "github_repository" {
  description = "owner/repo allowed to assume these roles."
  type        = string
}
variable "env" {
  description = "Environment these roles deploy (matches the GitHub environment name)."
  type        = string
}
variable "create_provider" {
  description = "Create the account's GitHub OIDC provider (once per account)."
  type        = bool
  default     = true
}
variable "ecr_repository_arns" {
  description = "Repositories CI may push to (empty: no ecr-push role in this account)."
  type        = list(string)
  default     = []
}
variable "state_bucket_arn" {
  type = string
}
variable "kms_key_arn" {
  type = string
}
