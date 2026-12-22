variable "name" {
  type = string
}
variable "cidr" {
  description = "VPC CIDR (/16). Subnets: app /20 x2, database /24 x2, public /24 x2, firewall /28 x2."
  type        = string
}
variable "azs" {
  type = list(string)
  validation {
    condition     = length(var.azs) >= 2
    error_message = "Use at least two availability zones."
  }
}
variable "single_nat_gateway" {
  description = "One NAT gateway for all AZs (cheaper; non-production)."
  type        = bool
  default     = false
}
variable "enable_egress_firewall" {
  description = "Route private egress through AWS Network Firewall with a domain allow-list (SC-28)."
  type        = bool
  default     = true
}
variable "egress_allowed_domains" {
  description = "Domains workloads may reach on the internet (TLS SNI / HTTP Host)."
  type        = list(string)
  default     = ["api.anthropic.com"]
}
variable "interface_endpoints" {
  description = "AWS services reached privately through interface VPC endpoints."
  type        = list(string)
  default     = ["ecr.api", "ecr.dkr", "sts", "logs", "monitoring", "secretsmanager", "kms", "eks", "eks-auth", "ec2", "elasticloadbalancing", "autoscaling"]
}
variable "kms_key_arn" {
  type = string
}
variable "flow_log_retention_days" {
  type    = number
  default = 90
}
