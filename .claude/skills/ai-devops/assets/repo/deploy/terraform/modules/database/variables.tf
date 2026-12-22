variable "name" {
  type = string
}
variable "db_name" {
  description = "Initial database name."
  type        = string
}
variable "vpc_id" {
  type = string
}
variable "subnet_ids" {
  type = list(string)
}
variable "allowed_cidrs" {
  description = "App subnets (pods use VPC CNI addresses) allowed to connect on 5432."
  type        = list(string)
}
variable "kms_key_arn" {
  type = string
}
variable "instance_class" {
  type    = string
  default = "db.t4g.medium"
}
variable "engine_version" {
  type    = string
  default = "17"
}
variable "allocated_storage" {
  type    = number
  default = 20
}
variable "multi_az" {
  type    = bool
  default = false
}
variable "backup_retention_days" {
  type    = number
  default = 7
}
variable "deletion_protection" {
  type    = bool
  default = true
}
