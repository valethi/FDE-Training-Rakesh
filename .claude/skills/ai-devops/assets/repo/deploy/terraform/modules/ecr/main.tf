# Implements: T-041, T-046, SC-29, SC-39
# Immutable, scanned, KMS-encrypted repositories. Images are built once in the non-production
# account and replicated to production, so every environment runs the same digest.
data "aws_region" "current" {}
data "aws_caller_identity" "current" {}

resource "aws_ecr_repository" "this" {
  for_each             = toset(var.repositories)
  name                 = each.value
  image_tag_mutability = "IMMUTABLE"
  image_scanning_configuration {
    scan_on_push = true
  }
  encryption_configuration {
    encryption_type = "KMS"
    kms_key         = var.kms_key_arn
  }
}

resource "aws_ecr_lifecycle_policy" "this" {
  for_each   = aws_ecr_repository.this
  repository = each.value.name
  policy = jsonencode({
    rules = [
      {
        rulePriority = 1
        description  = "Expire untagged images after 7 days"
        selection    = { tagStatus = "untagged", countType = "sinceImagePushed", countUnit = "days", countNumber = 7 }
        action       = { type = "expire" }
      },
      {
        rulePriority = 2
        description  = "Keep the last 100 images"
        selection    = { tagStatus = "any", countType = "imageCountMoreThan", countNumber = 100 }
        action       = { type = "expire" }
      },
    ]
  })
}

resource "aws_ecr_replication_configuration" "this" {
  count = length(var.replicate_to_registry_ids) > 0 ? 1 : 0
  replication_configuration {
    rule {
      dynamic "destination" {
        for_each = var.replicate_to_registry_ids
        content {
          region      = data.aws_region.current.region
          registry_id = destination.value
        }
      }
      dynamic "repository_filter" {
        for_each = var.repositories
        content {
          filter      = repository_filter.value
          filter_type = "PREFIX_MATCH"
        }
      }
    }
  }
}

data "aws_iam_policy_document" "registry" {
  count = length(var.allow_replication_from_account_ids) > 0 ? 1 : 0
  statement {
    sid       = "AllowReplicationFromBuildAccount"
    actions   = ["ecr:CreateRepository", "ecr:ReplicateImage"]
    resources = ["arn:aws:ecr:${data.aws_region.current.region}:${data.aws_caller_identity.current.account_id}:repository/*"]
    principals {
      type        = "AWS"
      identifiers = [for id in var.allow_replication_from_account_ids : "arn:aws:iam::${id}:root"]
    }
  }
}

resource "aws_ecr_registry_policy" "this" {
  count  = length(var.allow_replication_from_account_ids) > 0 ? 1 : 0
  policy = data.aws_iam_policy_document.registry[0].json
}
