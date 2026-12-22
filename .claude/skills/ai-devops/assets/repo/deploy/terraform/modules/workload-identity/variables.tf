variable "cluster_name" {
  type = string
}
variable "app" {
  description = "App name: also the Kubernetes namespace and service account."
  type        = string
}
variable "env" {
  type = string
}
variable "kms_key_arn" {
  type = string
}
variable "bucket_arn" {
  type = string
}
variable "read_prefixes" {
  description = "S3 key prefixes the app may read (e.g. inbox/)."
  type        = list(string)
}
variable "write_prefixes" {
  description = "S3 key prefixes the app may write (e.g. results/)."
  type        = list(string)
}
variable "secret_names" {
  description = "Secrets Manager names (without the random suffix) the app may read."
  type        = list(string)
}
variable "db_resource_id" {
  description = "RDS resource ID for IAM database auth; empty when the results index is off."
  type        = string
  default     = ""
}
