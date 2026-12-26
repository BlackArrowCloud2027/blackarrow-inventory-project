data "aws_iam_openid_connect_provider" "github" {
  arn = "arn:aws:iam::${var.expected_account_id}:oidc-provider/token.actions.githubusercontent.com"
}
