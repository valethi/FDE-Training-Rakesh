variable "repositories" {
  description = "One repository per app (the app folder name)."
  type        = list(string)
}
variable "kms_key_arn" {
  type = string
}
variable "replicate_to_registry_ids" {
  description = "Account IDs to replicate images to (production pulls from its own registry)."
  type        = list(string)
  default     = []
}
variable "allow_replication_from_account_ids" {
  description = "Source accounts allowed to replicate into this registry."
  type        = list(string)
  default     = []
}
