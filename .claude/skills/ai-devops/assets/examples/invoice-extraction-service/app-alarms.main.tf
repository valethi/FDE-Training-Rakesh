# Implements: T-047, NFR-15, SC-12
# Metrics from an LLM app's structured per-item events (common-logging log_event) and the SC-12 alarms.
# Fluent Bit (Container Insights) merges JSON log lines under "log_processed" and adds
# kubernetes.namespace_name; T-047's synthetic-event test confirms these paths.
locals {
  namespace = "Apps/${var.name}"
  base      = "$.kubernetes.namespace_name = \"${var.app}\" && $.log_processed.event = \"${var.event}\""
  metrics = {
    ItemsProcessed = { pattern = "{ ${local.base} }", value = "1", default = "0" }
    ApiErrors      = { pattern = "{ ${local.base} && $.log_processed.reason_codes[0] = \"API_ERROR\" }", value = "1", default = "0" }
    NeedsReview    = { pattern = "{ ${local.base} && $.log_processed.outcome = \"needs_review\" }", value = "1", default = "0" }
    ClaudeCostUsd  = { pattern = "{ ${local.base} }", value = "$.log_processed.cost_usd", default = null }
  }
}

resource "aws_cloudwatch_log_metric_filter" "this" {
  for_each       = local.metrics
  name           = "${var.name}-${each.key}"
  log_group_name = var.log_group_name
  pattern        = each.value.pattern
  metric_transformation {
    name          = each.key
    namespace     = local.namespace
    value         = each.value.value
    default_value = each.value.default
  }
}

resource "aws_cloudwatch_metric_alarm" "api_error_rate" {
  alarm_name          = "${var.name}-api-error-rate"
  alarm_description   = "SC-12: more than ${var.api_error_rate_threshold * 100}% of items ended in API_ERROR over 15 minutes"
  comparison_operator = "GreaterThanThreshold"
  threshold           = var.api_error_rate_threshold
  evaluation_periods  = 1
  treat_missing_data  = "notBreaching"
  alarm_actions       = [var.alarm_topic_arn]
  ok_actions          = [var.alarm_topic_arn]

  metric_query {
    id          = "rate"
    expression  = "IF(processed > 0, errors / processed, 0)"
    label       = "API_ERROR rate"
    return_data = true
  }
  metric_query {
    id = "errors"
    metric {
      metric_name = "ApiErrors"
      namespace   = local.namespace
      period      = 900
      stat        = "Sum"
    }
  }
  metric_query {
    id = "processed"
    metric {
      metric_name = "ItemsProcessed"
      namespace   = local.namespace
      period      = 900
      stat        = "Sum"
    }
  }
  depends_on = [aws_cloudwatch_log_metric_filter.this]
}

resource "aws_cloudwatch_metric_alarm" "daily_cost" {
  alarm_name          = "${var.name}-claude-daily-cost"
  alarm_description   = "SC-12: Claude spend today above 120% of the daily budget (${var.daily_cost_budget_usd} USD)"
  namespace           = local.namespace
  metric_name         = "ClaudeCostUsd"
  statistic           = "Sum"
  period              = 86400
  evaluation_periods  = 1
  comparison_operator = "GreaterThanThreshold"
  threshold           = var.daily_cost_budget_usd * 1.2
  treat_missing_data  = "notBreaching"
  alarm_actions       = [var.alarm_topic_arn]
  depends_on          = [aws_cloudwatch_log_metric_filter.this]
}
