output "endpoint" {
  value = aws_db_instance.this.address
}
output "resource_id" {
  description = "For rds-db:connect IAM policies."
  value       = aws_db_instance.this.resource_id
}
