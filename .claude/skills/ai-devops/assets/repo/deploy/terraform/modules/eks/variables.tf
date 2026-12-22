variable "name" {
  type = string
}
variable "kubernetes_version" {
  description = "EKS version; upgrade one minor at a time."
  type        = string
}
variable "vpc_id" {
  type = string
}
variable "vpc_cidr" {
  type = string
}
variable "subnet_ids" {
  description = "Private app subnets for the control plane ENIs and nodes."
  type        = list(string)
}
variable "kms_key_arn" {
  type = string
}
variable "node_instance_types" {
  type    = list(string)
  default = ["m7i.large"]
}
variable "node_min" {
  type    = number
  default = 2
}
variable "node_max" {
  type    = number
  default = 4
}
variable "node_desired" {
  type    = number
  default = 2
}
variable "admin_role_arns" {
  description = "IAM roles (SSO permission sets or break-glass) with cluster-admin access entries."
  type        = list(string)
  default     = []
}
variable "viewer_role_arns" {
  description = "IAM roles with read-only access entries."
  type        = list(string)
  default     = []
}
variable "log_retention_days" {
  type    = number
  default = 90
}
