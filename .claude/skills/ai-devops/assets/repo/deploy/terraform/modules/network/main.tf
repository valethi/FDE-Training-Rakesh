# Implements: T-041, T-042, SC-15, SC-17, SC-28
# VPC across two AZs: private app subnets (EKS nodes, pods, internal ALB), isolated database subnets,
# public subnets for NAT only, and Network Firewall subnets. Private egress goes
# app subnet -> firewall endpoint (domain allow-list) -> NAT -> internet; AWS APIs use VPC endpoints.
data "aws_region" "current" {}

locals {
  az_count         = length(var.azs)
  app_subnets      = [for i in range(local.az_count) : cidrsubnet(var.cidr, 4, i)]
  database_subnets = [for i in range(local.az_count) : cidrsubnet(var.cidr, 8, 64 + i)]
  public_subnets   = [for i in range(local.az_count) : cidrsubnet(var.cidr, 8, 96 + i)]
  firewall_subnets = [for i in range(local.az_count) : cidrsubnet(var.cidr, 12, 1600 + i)]
  nat_count        = var.single_nat_gateway ? 1 : local.az_count
  fw_endpoints = var.enable_egress_firewall ? {
    for s in tolist(aws_networkfirewall_firewall.this[0].firewall_status[0].sync_states) :
    s.availability_zone => s.attachment[0].endpoint_id
  } : {}
}

resource "aws_vpc" "this" {
  cidr_block           = var.cidr
  enable_dns_support   = true
  enable_dns_hostnames = true
  tags                 = { Name = var.name }
}

resource "aws_default_security_group" "this" {
  vpc_id = aws_vpc.this.id # no rules: nothing may use the default security group
}

resource "aws_internet_gateway" "this" {
  vpc_id = aws_vpc.this.id
  tags   = { Name = var.name }
}

resource "aws_subnet" "public" {
  count             = local.az_count
  vpc_id            = aws_vpc.this.id
  cidr_block        = local.public_subnets[count.index]
  availability_zone = var.azs[count.index]
  tags              = { Name = "${var.name}-public-${var.azs[count.index]}" }
}

resource "aws_subnet" "app" {
  count             = local.az_count
  vpc_id            = aws_vpc.this.id
  cidr_block        = local.app_subnets[count.index]
  availability_zone = var.azs[count.index]
  tags = {
    Name                              = "${var.name}-app-${var.azs[count.index]}"
    "kubernetes.io/role/internal-elb" = "1" # internal ALBs only (SC-15)
  }
}

resource "aws_subnet" "database" {
  count             = local.az_count
  vpc_id            = aws_vpc.this.id
  cidr_block        = local.database_subnets[count.index]
  availability_zone = var.azs[count.index]
  tags              = { Name = "${var.name}-db-${var.azs[count.index]}" }
}

resource "aws_subnet" "firewall" {
  count             = var.enable_egress_firewall ? local.az_count : 0
  vpc_id            = aws_vpc.this.id
  cidr_block        = local.firewall_subnets[count.index]
  availability_zone = var.azs[count.index]
  tags              = { Name = "${var.name}-fw-${var.azs[count.index]}" }
}

resource "aws_eip" "nat" {
  count  = local.nat_count
  domain = "vpc"
  tags   = { Name = "${var.name}-nat-${count.index}" }
}

resource "aws_nat_gateway" "this" {
  count         = local.nat_count
  allocation_id = aws_eip.nat[count.index].id
  subnet_id     = aws_subnet.public[count.index].id
  tags          = { Name = "${var.name}-nat-${count.index}" }
  depends_on    = [aws_internet_gateway.this]
}

# Public route table: internet via IGW; return traffic to app subnets goes back through the firewall.
resource "aws_route_table" "public" {
  vpc_id = aws_vpc.this.id
  tags   = { Name = "${var.name}-public" }
}

resource "aws_route" "public_internet" {
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = "0.0.0.0/0"
  gateway_id             = aws_internet_gateway.this.id
}

resource "aws_route" "public_return_via_firewall" {
  count                  = var.enable_egress_firewall ? local.az_count : 0
  route_table_id         = aws_route_table.public.id
  destination_cidr_block = local.app_subnets[count.index]
  vpc_endpoint_id        = local.fw_endpoints[var.azs[count.index]]
}

resource "aws_route_table_association" "public" {
  count          = local.az_count
  subnet_id      = aws_subnet.public[count.index].id
  route_table_id = aws_route_table.public.id
}

# Firewall subnets: inspected traffic continues to the NAT gateway.
resource "aws_route_table" "firewall" {
  count  = var.enable_egress_firewall ? local.az_count : 0
  vpc_id = aws_vpc.this.id
  tags   = { Name = "${var.name}-fw-${var.azs[count.index]}" }
}

resource "aws_route" "firewall_to_nat" {
  count                  = var.enable_egress_firewall ? local.az_count : 0
  route_table_id         = aws_route_table.firewall[count.index].id
  destination_cidr_block = "0.0.0.0/0"
  nat_gateway_id         = aws_nat_gateway.this[var.single_nat_gateway ? 0 : count.index].id
}

resource "aws_route_table_association" "firewall" {
  count          = var.enable_egress_firewall ? local.az_count : 0
  subnet_id      = aws_subnet.firewall[count.index].id
  route_table_id = aws_route_table.firewall[count.index].id
}

# App subnets: default route through the firewall endpoint in the same AZ (or straight to NAT without it).
resource "aws_route_table" "app" {
  count  = local.az_count
  vpc_id = aws_vpc.this.id
  tags   = { Name = "${var.name}-app-${var.azs[count.index]}" }
}

resource "aws_route" "app_egress" {
  count                  = local.az_count
  route_table_id         = aws_route_table.app[count.index].id
  destination_cidr_block = "0.0.0.0/0"
  vpc_endpoint_id        = var.enable_egress_firewall ? local.fw_endpoints[var.azs[count.index]] : null
  nat_gateway_id         = var.enable_egress_firewall ? null : aws_nat_gateway.this[var.single_nat_gateway ? 0 : count.index].id
}

resource "aws_route_table_association" "app" {
  count          = local.az_count
  subnet_id      = aws_subnet.app[count.index].id
  route_table_id = aws_route_table.app[count.index].id
}

# Database subnets: no internet route at all.
resource "aws_route_table" "database" {
  vpc_id = aws_vpc.this.id
  tags   = { Name = "${var.name}-db" }
}

resource "aws_route_table_association" "database" {
  count          = local.az_count
  subnet_id      = aws_subnet.database[count.index].id
  route_table_id = aws_route_table.database.id
}

# --- Network Firewall: allow-list of domains (SC-28) ---
resource "aws_networkfirewall_rule_group" "egress_allowlist" {
  count    = var.enable_egress_firewall ? 1 : 0
  name     = "${var.name}-egress-allowlist"
  type     = "STATEFUL"
  capacity = 100
  rule_group {
    rules_source {
      rules_source_list {
        generated_rules_type = "ALLOWLIST"
        target_types         = ["TLS_SNI", "HTTP_HOST"]
        targets              = var.egress_allowed_domains
      }
    }
  }
}

resource "aws_networkfirewall_firewall_policy" "this" {
  count = var.enable_egress_firewall ? 1 : 0
  name  = "${var.name}-egress"
  firewall_policy {
    stateless_default_actions          = ["aws:forward_to_sfe"]
    stateless_fragment_default_actions = ["aws:forward_to_sfe"]
    stateful_rule_group_reference {
      resource_arn = aws_networkfirewall_rule_group.egress_allowlist[0].arn
    }
  }
  encryption_configuration {
    key_id = var.kms_key_arn
    type   = "CUSTOMER_KMS"
  }
}

resource "aws_networkfirewall_firewall" "this" {
  count               = var.enable_egress_firewall ? 1 : 0
  name                = "${var.name}-egress"
  vpc_id              = aws_vpc.this.id
  firewall_policy_arn = aws_networkfirewall_firewall_policy.this[0].arn
  delete_protection   = true
  dynamic "subnet_mapping" {
    for_each = aws_subnet.firewall
    content {
      subnet_id = subnet_mapping.value.id
    }
  }
  encryption_configuration {
    key_id = var.kms_key_arn
    type   = "CUSTOMER_KMS"
  }
}

resource "aws_cloudwatch_log_group" "firewall" {
  count             = var.enable_egress_firewall ? 1 : 0
  name              = "/aws/network-firewall/${var.name}"
  retention_in_days = var.flow_log_retention_days
  kms_key_id        = var.kms_key_arn
}

resource "aws_networkfirewall_logging_configuration" "this" {
  count        = var.enable_egress_firewall ? 1 : 0
  firewall_arn = aws_networkfirewall_firewall.this[0].arn
  logging_configuration {
    log_destination_config {
      log_type             = "ALERT"
      log_destination_type = "CloudWatchLogs"
      log_destination      = { logGroup = aws_cloudwatch_log_group.firewall[0].name }
    }
  }
}

# --- VPC endpoints: AWS APIs stay inside the VPC ---
resource "aws_security_group" "endpoints" {
  name        = "${var.name}-vpc-endpoints"
  description = "HTTPS from the VPC to interface endpoints"
  vpc_id      = aws_vpc.this.id
}

resource "aws_vpc_security_group_ingress_rule" "endpoints_https" {
  security_group_id = aws_security_group.endpoints.id
  cidr_ipv4         = var.cidr
  from_port         = 443
  to_port           = 443
  ip_protocol       = "tcp"
}

resource "aws_vpc_endpoint" "s3" {
  vpc_id            = aws_vpc.this.id
  service_name      = "com.amazonaws.${data.aws_region.current.region}.s3"
  vpc_endpoint_type = "Gateway"
  route_table_ids   = aws_route_table.app[*].id
}

resource "aws_vpc_endpoint" "interface" {
  for_each            = toset(var.interface_endpoints)
  vpc_id              = aws_vpc.this.id
  service_name        = "com.amazonaws.${data.aws_region.current.region}.${each.key}"
  vpc_endpoint_type   = "Interface"
  private_dns_enabled = true
  subnet_ids          = aws_subnet.app[*].id
  security_group_ids  = [aws_security_group.endpoints.id]
}

# --- Flow logs ---
resource "aws_cloudwatch_log_group" "flow" {
  name              = "/aws/vpc/${var.name}/flow"
  retention_in_days = var.flow_log_retention_days
  kms_key_id        = var.kms_key_arn
}

data "aws_iam_policy_document" "flow_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["vpc-flow-logs.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "flow" {
  name               = "${var.name}-vpc-flow-logs"
  assume_role_policy = data.aws_iam_policy_document.flow_assume.json
}

data "aws_iam_policy_document" "flow" {
  statement {
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogStreams"]
    resources = ["${aws_cloudwatch_log_group.flow.arn}:*"]
  }
}

resource "aws_iam_role_policy" "flow" {
  role   = aws_iam_role.flow.id
  policy = data.aws_iam_policy_document.flow.json
}

resource "aws_flow_log" "this" {
  vpc_id          = aws_vpc.this.id
  traffic_type    = "ALL"
  log_destination = aws_cloudwatch_log_group.flow.arn
  iam_role_arn    = aws_iam_role.flow.arn
}
