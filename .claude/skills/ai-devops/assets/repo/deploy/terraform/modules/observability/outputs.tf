output "alarm_topic_arn" {
  value = aws_sns_topic.alarms.arn
}
output "application_log_group" {
  value = aws_cloudwatch_log_group.application.name
}
