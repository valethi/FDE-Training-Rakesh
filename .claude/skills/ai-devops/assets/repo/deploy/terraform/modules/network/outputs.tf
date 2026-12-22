output "vpc_id" {
  value = aws_vpc.this.id
}
output "app_subnet_ids" {
  value = aws_subnet.app[*].id
}
output "app_subnet_cidrs" {
  value = aws_subnet.app[*].cidr_block
}
output "database_subnet_ids" {
  value = aws_subnet.database[*].id
}
output "database_subnet_cidrs" {
  value = aws_subnet.database[*].cidr_block
}
