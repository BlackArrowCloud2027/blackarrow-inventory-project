# Read-only deployment verification. Save in the repository's scripts directory.
$ErrorActionPreference = 'Stop'

function Assert-Check {
    param([bool]$Passed, [string]$Label)
    if (-not $Passed) { throw "$Label : FAILED" }
    Write-Host "$Label : PASSED" -ForegroundColor Green
}

function Get-AwsJson {
    param([string[]]$Arguments)
    $raw = & aws @Arguments --profile blackarrow-lab --region us-east-1 --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "AWS CLI failed: $($Arguments[0]) $($Arguments[1])" }
    return (($raw -join "`n") | ConvertFrom-Json)
}

function Get-TfOutput {
    param([string]$Name)
    $value = & terraform output -raw $Name
    if ($LASTEXITCODE -ne 0 -or -not $value) { throw "Terraform output unavailable: $Name" }
    return ([string]$value).Trim()
}

function Test-Set {
    param([object[]]$Actual, [object[]]$Expected)
    return (($Actual.Count -eq $Expected.Count) -and
        (($Actual | Sort-Object -CaseSensitive) -join '|') -ceq
        (($Expected | Sort-Object -CaseSensitive) -join '|'))
}

$dev = Join-Path $PSScriptRoot '..\terraform\environments\dev'
Push-Location $dev
try {
    $account = $env:TF_VAR_expected_account_id
    if ($account -notmatch '^\d{12}$' -or $env:AWS_PROFILE -ne 'blackarrow-lab') {
        throw 'Restore the authorized AWS profile and independently verified expected account ID first.'
    }
    $identity = Get-AwsJson @('sts','get-caller-identity')
    Assert-Check ($identity.Account -ceq $account) 'AWS account'
    $workspace = & terraform workspace show
    if ($LASTEXITCODE -ne 0 -or $workspace -ne 'default') { throw 'Unexpected Terraform workspace.' }

    $bucket = Get-TfOutput 'report_bucket_name'
    $name = Get-TfOutput 'lambda_function_name'
    $roleName = Get-TfOutput 'lambda_execution_role_name'
    $roleArn = Get-TfOutput 'lambda_execution_role_arn'
    $log = Get-TfOutput 'cloudwatch_log_group_name'
    $scope = @('--bucket',$bucket,'--expected-bucket-owner',$account)

    $pab = (Get-AwsJson (@('s3api','get-public-access-block') + $scope)).PublicAccessBlockConfiguration
    Assert-Check ($pab.BlockPublicAcls -and $pab.IgnorePublicAcls -and $pab.BlockPublicPolicy -and $pab.RestrictPublicBuckets) 'All four S3 public access blocks'

    $version = Get-AwsJson (@('s3api','get-bucket-versioning') + $scope)
    Assert-Check ($version.Status -ceq 'Enabled') 'S3 versioning'
    $ownership = Get-AwsJson (@('s3api','get-bucket-ownership-controls') + $scope)
    Assert-Check (Test-Set @($ownership.OwnershipControls.Rules.ObjectOwnership) @('BucketOwnerEnforced')) 'S3 object ownership'
    $enc = Get-AwsJson (@('s3api','get-bucket-encryption') + $scope)
    Assert-Check (Test-Set @($enc.ServerSideEncryptionConfiguration.Rules.ApplyServerSideEncryptionByDefault.SSEAlgorithm) @('AES256')) 'S3 default encryption'
    $status = Get-AwsJson (@('s3api','get-bucket-policy-status') + $scope)
    Assert-Check ($status.PolicyStatus.IsPublic -eq $false) 'S3 policy not public'
    $bucketPolicy = (Get-AwsJson (@('s3api','get-bucket-policy') + $scope)).Policy | ConvertFrom-Json
    $deny = @($bucketPolicy.Statement | Where-Object { $_.Sid -ceq 'DenyInsecureTransport' })
    Assert-Check ($deny.Count -eq 1) 'HTTPS deny statement present'
    $stmt = $deny[0]
    Assert-Check ($stmt.Effect -ceq 'Deny' -and $stmt.Principal -ceq '*' -and
        (Test-Set @($stmt.Action) @('s3:*')) -and
        (Test-Set @($stmt.Resource) @("arn:aws:s3:::$bucket","arn:aws:s3:::$bucket/*")) -and
        ([string]$stmt.Condition.Bool.'aws:SecureTransport' -eq 'false')) 'HTTPS deny scope'

    $cfg = Get-AwsJson @('lambda','get-function-configuration','--function-name',$name)
    Assert-Check ($cfg.State -ceq 'Active' -and $cfg.LastUpdateStatus -ceq 'Successful' -and
        $cfg.Runtime -ceq 'python3.13' -and $cfg.MemorySize -eq 512 -and
        $cfg.Timeout -eq 300 -and $cfg.EphemeralStorage.Size -eq 512 -and
        $cfg.Handler -ceq 'src.lambda_handler.lambda_handler' -and
        (Test-Set @($cfg.Architectures) @('x86_64'))) 'Lambda runtime and readiness'
    Assert-Check ($cfg.Role -ceq $roleArn) 'Lambda execution role association'

    $role = (Get-AwsJson @('iam','get-role','--role-name',$roleName)).Role
    $trust = @($role.AssumeRolePolicyDocument.Statement)
    Assert-Check ($role.Arn -ceq $roleArn -and $trust.Count -eq 1) 'IAM role identity and trust statement count'
    Assert-Check ($trust[0].Effect -ceq 'Allow' -and
        (Test-Set @($trust[0].Action) @('sts:AssumeRole')) -and
        (Test-Set @($trust[0].Principal.Service) @('lambda.amazonaws.com')) -and
        (@($trust[0].Principal.PSObject.Properties.Name).Count -eq 1)) 'Lambda service trust'
    $inline = Get-AwsJson @('iam','list-role-policies','--role-name',$roleName)
        $failurePolicyName = 'blackarrow-inventory-dev-lambda-failure-policy'

    $expectedInlinePolicies = @(
        'cloudwatch-logging'
        'inventory-discovery'
        'report-publication'
        $failurePolicyName
    )

    Assert-Check (Test-Set @($inline.PolicyNames) $expectedInlinePolicies) 'Four expected inline policies'

    $attached = Get-AwsJson @('iam','list-attached-role-policies','--role-name',$roleName)
    Assert-Check (@($attached.AttachedPolicies).Count -eq 0) 'No attached managed policies'

    $discovery = (Get-AwsJson @('iam','get-role-policy','--role-name',$roleName,'--policy-name','inventory-discovery')).PolicyDocument
    $expected = @{
        EC2AndEBSDiscovery = @{ Actions=@('ec2:DescribeInstances','ec2:DescribeVolumes','ec2:DescribeRegions'); Resource='*' }
        RDSDiscovery = @{ Actions=@('rds:DescribeDBInstances','rds:ListTagsForResource'); Resource='*' }
        S3BucketDiscovery = @{ Actions=@('s3:ListAllMyBuckets'); Resource='*' }
        S3BucketConfigurationDiscovery = @{ Actions=@('s3:GetBucketLocation','s3:GetBucketTagging','s3:GetEncryptionConfiguration','s3:GetBucketPublicAccessBlock','s3:GetBucketPolicyStatus','s3:GetBucketVersioning','s3:GetLifecycleConfiguration','s3:GetBucketLogging'); Resource='arn:aws:s3:::*' }
    }
    Assert-Check (Test-Set @($discovery.Statement.Sid) @($expected.Keys)) 'Inventory discovery statements'
    foreach ($item in $discovery.Statement) {
        $rule = $expected[$item.Sid]
        Assert-Check ($item.Effect -ceq 'Allow' -and
            (Test-Set @($item.Action) @($rule.Actions)) -and
            (Test-Set @($item.Resource) @($rule.Resource))) "Discovery policy $($item.Sid)"
    }

    $publication = (Get-AwsJson @('iam','get-role-policy','--role-name',$roleName,'--policy-name','report-publication')).PolicyDocument
    $pub = @($publication.Statement)
    Assert-Check ($pub.Count -eq 1 -and $pub[0].Effect -ceq 'Allow' -and
        (Test-Set @($pub[0].Action) @('s3:PutObject')) -and
        (Test-Set @($pub[0].Resource) @("arn:aws:s3:::$bucket/inventory/*"))) 'S3 publication action and scope'

    $logging = (Get-AwsJson @('iam','get-role-policy','--role-name',$roleName,'--policy-name','cloudwatch-logging')).PolicyDocument
    $ls = @($logging.Statement)
    $streamArn = "arn:aws:logs:us-east-1:${account}:log-group:${log}:log-stream:*"
    Assert-Check ($ls.Count -eq 1 -and $ls[0].Effect -ceq 'Allow' -and
        (Test-Set @($ls[0].Action) @('logs:CreateLogStream','logs:PutLogEvents')) -and
        (Test-Set @($ls[0].Resource) @($streamArn))) 'CloudWatch logging actions and scope'

    # Validate the Lambda asynchronous failure destination policy.

    $failureQueueArn = "arn:aws:sqs:us-east-1:${account}:blackarrow-inventory-dev-lambda-failure"

    $failurePolicy = (Get-AwsJson @(
        'iam'
        'get-role-policy'
        '--role-name'
        $roleName
        '--policy-name'
        $failurePolicyName
    )).PolicyDocument

    $fs = @($failurePolicy.Statement)

    Assert-Check (
        $fs.Count -eq 1 -and
        $fs[0].Sid -ceq 'PublishLambdaExecutionFailure' -and
        $fs[0].Effect -ceq 'Allow' -and
        (Test-Set @($fs[0].Action) @('sqs:SendMessage')) -and
        (Test-Set @($fs[0].Resource) @($failureQueueArn)) -and
        (Test-Set @($fs[0].PSObject.Properties.Name) @(
            'Sid', 'Effect', 'Action', 'Resource'
        ))
    ) 'Lambda failure destination action and scope'

    Write-Host 'Phase 13 Lambda and S3 security recheck: PASSED' -ForegroundColor Green
}
finally {
    Pop-Location
}
