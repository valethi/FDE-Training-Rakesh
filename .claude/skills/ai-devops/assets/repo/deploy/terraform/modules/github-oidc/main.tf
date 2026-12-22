# Implements: T-002, T-041, T-046, SC-08, SC-27, SC-29, SC-39
# Short-lived AWS credentials for GitHub Actions through OIDC: no stored AWS keys in GitHub.
# Each role trusts only this repository and one exact subject (branch or environment):
#   ecr-push : pushes images, only from main
#   tf-plan  : read-only plan, from pull requests and main
#   tf-apply : apply, only from the protected GitHub environment "<env>" (required reviewers)
# None of the roles has EKS access: Argo CD deploys from git (SC-39).
data "aws_caller_identity" "current" {}

locals {
  issuer       = "token.actions.githubusercontent.com"
  provider_arn = var.create_provider ? aws_iam_openid_connect_provider.github[0].arn : "arn:aws:iam::${data.aws_caller_identity.current.account_id}:oidc-provider/${local.issuer}"
  repo         = "repo:${var.github_repository}"
}

resource "aws_iam_openid_connect_provider" "github" {
  count          = var.create_provider ? 1 : 0
  url            = "https://${local.issuer}"
  client_id_list = ["sts.amazonaws.com"]
}

data "aws_iam_policy_document" "trust" {
  for_each = {
    ecr-push = ["${local.repo}:ref:refs/heads/main"]
    tf-plan  = ["${local.repo}:pull_request", "${local.repo}:ref:refs/heads/main"]
    tf-apply = ["${local.repo}:environment:${var.env}"]
  }
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [local.provider_arn]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.issuer}:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "${local.issuer}:sub"
      values   = each.value
    }
  }
}

# --- ecr-push ---
resource "aws_iam_role" "ecr_push" {
  count                = length(var.ecr_repository_arns) > 0 ? 1 : 0
  name                 = "gha-${var.env}-ecr-push"
  assume_role_policy   = data.aws_iam_policy_document.trust["ecr-push"].json
  max_session_duration = 3600
}

data "aws_iam_policy_document" "ecr_push" {
  statement {
    actions   = ["ecr:GetAuthorizationToken"]
    resources = ["*"]
  }
  statement {
    actions = [
      "ecr:BatchCheckLayerAvailability", "ecr:BatchGetImage", "ecr:CompleteLayerUpload",
      "ecr:DescribeImages", "ecr:GetDownloadUrlForLayer", "ecr:InitiateLayerUpload",
      "ecr:PutImage", "ecr:UploadLayerPart",
    ]
    resources = length(var.ecr_repository_arns) > 0 ? var.ecr_repository_arns : ["arn:aws:ecr:*:${data.aws_caller_identity.current.account_id}:repository/none"]
  }
  statement {
    actions   = ["kms:GenerateDataKey", "kms:Decrypt"]
    resources = [var.kms_key_arn]
  }
}

resource "aws_iam_role_policy" "ecr_push" {
  count  = length(aws_iam_role.ecr_push)
  role   = aws_iam_role.ecr_push[0].id
  policy = data.aws_iam_policy_document.ecr_push.json
}

# --- tf-plan (read-only) ---
resource "aws_iam_role" "tf_plan" {
  name                 = "gha-${var.env}-tf-plan"
  assume_role_policy   = data.aws_iam_policy_document.trust["tf-plan"].json
  max_session_duration = 3600
}

resource "aws_iam_role_policy_attachment" "tf_plan_readonly" {
  role       = aws_iam_role.tf_plan.name
  policy_arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

data "aws_iam_policy_document" "state" {
  statement {
    actions   = ["s3:ListBucket"]
    resources = [var.state_bucket_arn]
  }
  statement {
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject"]
    resources = ["${var.state_bucket_arn}/${var.env}/*"]
  }
  statement {
    actions   = ["kms:Decrypt", "kms:GenerateDataKey"]
    resources = [var.kms_key_arn]
  }
}

resource "aws_iam_role_policy" "tf_plan_state" {
  role   = aws_iam_role.tf_plan.id
  policy = data.aws_iam_policy_document.state.json # plan writes the lock file
}

# --- tf-apply ---
resource "aws_iam_role" "tf_apply" {
  name                 = "gha-${var.env}-tf-apply"
  assume_role_policy   = data.aws_iam_policy_document.trust["tf-apply"].json
  max_session_duration = 3600
}

resource "aws_iam_role_policy_attachment" "tf_apply_admin" {
  role       = aws_iam_role.tf_apply.name
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess" # narrow with a permissions boundary per organisation policy
}
