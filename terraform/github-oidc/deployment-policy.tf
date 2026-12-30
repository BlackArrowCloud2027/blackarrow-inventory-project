# Phase 15.12C: proposed CI permissions. Review a saved administrative plan
# before attaching these policies. The application workflow never applies this root.

locals {
  deployment_artifact_object_arn = "${aws_s3_bucket.deployment_artifacts.arn}/*"
  deployment_artifact_file_arns = [
    for filename in ["deployment.tfplan", "blackarrow-inventory.zip", "deployment-manifest.json"] :
    "${aws_s3_bucket.deployment_artifacts.arn}/dev/deployments/*/${filename}"
  ]
  deployment_validation_tag_key   = "DeploymentValidation"
  deployment_validation_tag_value = "phase15-12-validation"
}

# Extend the planning role without changing its existing state-write deny.
data "aws_iam_policy_document" "terraform_plan_artifacts" {
  statement {
    sid       = "PublishNewEncryptedArtifacts"
    effect    = "Allow"
    actions   = ["s3:PutObject"]
    resources = local.deployment_artifact_file_arns

    condition {
      test     = "Null"
      variable = "s3:if-none-match"
      values   = ["false"]
    }

    condition {
      test     = "StringEquals"
      variable = "s3:x-amz-server-side-encryption"
      values   = ["AES256"]
    }
  }

  statement {
    sid    = "DenyArtifactDeletion"
    effect = "Deny"
    actions = [
      "s3:DeleteObject",
      "s3:DeleteObjectVersion"
    ]
    resources = [local.deployment_artifact_object_arn]
  }

  statement {
    sid       = "DenyUnconditionalArtifactWrites"
    effect    = "Deny"
    actions   = ["s3:PutObject"]
    resources = [local.deployment_artifact_object_arn]

    condition {
      test     = "Null"
      variable = "s3:if-none-match"
      values   = ["true"]
    }
  }
}

resource "aws_iam_role_policy" "terraform_plan_artifacts" {
  name   = "blackarrow-terraform-plan-artifacts-policy"
  role   = aws_iam_role.github["plan"].name
  policy = data.aws_iam_policy_document.terraform_plan_artifacts.json
}

# Use the existing reviewed read/lock policy as the baseline. Override the
# state-write deny ONLY in this separate apply-role document. Future changes
# to the baseline must also be reviewed for their effect on the apply role.
data "aws_iam_policy_document" "terraform_apply" {
  source_policy_documents = [data.aws_iam_policy_document.terraform_plan.json]

  statement {
    sid    = "DenyApplicationStateModification"
    effect = "Deny"
    actions = [
      "s3:DeleteObject",
      "s3:DeleteObjectVersion"
    ]
    resources = [local.plan_state_arn]
  }

  statement {
    sid       = "WriteApplicationState"
    effect    = "Allow"
    actions   = ["s3:PutObject"]
    resources = [local.plan_state_arn]
  }

  statement {
    sid       = "ReadDeploymentArtifactVersions"
    effect    = "Allow"
    actions   = ["s3:GetObjectVersion"]
    resources = local.deployment_artifact_file_arns
  }

  statement {
    sid    = "DenyArtifactMutationAndUnversionedReads"
    effect = "Deny"
    actions = [
      "s3:PutObject",
      "s3:DeleteObject",
      "s3:DeleteObjectVersion",
      "s3:GetObject"
    ]
    resources = [local.deployment_artifact_object_arn]
  }

  statement {
    sid       = "SetDeploymentValidationTag"
    effect    = "Allow"
    actions   = ["lambda:TagResource"]
    resources = [local.plan_lambda_arn]

    condition {
      test     = "ForAllValues:StringEquals"
      variable = "aws:TagKeys"
      values   = [local.deployment_validation_tag_key]
    }

    condition {
      test     = "Null"
      variable = "aws:TagKeys"
      values   = ["false"]
    }

    condition {
      test     = "StringEquals"
      variable = "aws:RequestTag/${local.deployment_validation_tag_key}"
      values   = [local.deployment_validation_tag_value]
    }
  }

  statement {
    sid       = "RemoveDeploymentValidationTag"
    effect    = "Allow"
    actions   = ["lambda:UntagResource"]
    resources = [local.plan_lambda_arn]

    condition {
      test     = "ForAllValues:StringEquals"
      variable = "aws:TagKeys"
      values   = [local.deployment_validation_tag_key]
    }

    condition {
      test     = "Null"
      variable = "aws:TagKeys"
      values   = ["false"]
    }
  }
}

resource "aws_iam_role_policy" "terraform_apply" {
  name   = "blackarrow-terraform-apply-policy"
  role   = aws_iam_role.github["apply"].name
  policy = data.aws_iam_policy_document.terraform_apply.json
}
