# Authentication-only roles. No identity-based permissions are attached.
resource "aws_iam_role" "github" {
  for_each = local.roles

  name                 = each.value.name
  description          = "Black Arrow GitHub Actions ${each.key} authentication-only role"
  max_session_duration = 3600

  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect = "Allow"
      Principal = {
        Federated = data.aws_iam_openid_connect_provider.github.arn
      }
      Action = "sts:AssumeRoleWithWebIdentity"
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "${local.github_subject_prefix}:environment:${each.value.environment}"
        }
      }
    }]
  })

  lifecycle {
    precondition {
      condition     = contains(data.aws_iam_openid_connect_provider.github.client_id_list, "sts.amazonaws.com")
      error_message = "The existing GitHub OIDC provider must support sts.amazonaws.com."
    }
  }
}
