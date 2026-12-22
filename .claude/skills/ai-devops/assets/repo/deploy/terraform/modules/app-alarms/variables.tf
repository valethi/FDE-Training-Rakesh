variable "name" {
  type = string
}
variable "app" {
  description = "App name = Kubernetes namespace whose logs are measured."
  type        = string
}
variable "event" {
  description = "Structured log event emitted once per processed item (fields: outcome, reason_codes, cost_usd)."
  type        = string
}
variable "log_group_name" {
  type = string
}
variable "alarm_topic_arn" {
  type = string
}
variable "daily_cost_budget_usd" {
  description = "Daily Claude spend budget; the alarm fires above 120% of it (SC-12)."
  type        = number
}
variable "api_error_rate_threshold" {
  description = "Share of items ending in API_ERROR over 15 minutes that raises an alarm (SC-12)."
  type        = number
  default     = 0.05
}
