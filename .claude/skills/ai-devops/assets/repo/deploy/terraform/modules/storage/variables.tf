variable "bucket_name" {
  type = string
}
variable "kms_key_arn" {
  type = string
}
variable "object_lock_days" {
  description = "Governance-mode retention on result and audit objects (0 disables Object Lock defaults)."
  type        = number
  default     = 0
}
variable "expire_days" {
  description = "Delete objects (and noncurrent versions) after this many days (data retention, BR/NFR)."
  type        = number
  default     = 90
}
variable "access_log_bucket" {
  description = "Bucket receiving S3 server access logs; empty disables them."
  type        = string
  default     = ""
}
