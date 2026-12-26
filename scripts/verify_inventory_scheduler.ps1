# Read-only verification of the Phase 13 development deployment.
# Run from the repository's scripts directory or from the repository root.
# No schedules are enabled, no messages are consumed, and no Lambda is invoked.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$expected = $env:TF_VAR_expected_account_id
$region = 'us-east-1'
$prefix = 'blackarrow-inventory-dev'
$script:passed = 0
function Assert-Check([bool]$Condition, [string]$Label) {
    if (-not $Condition) { throw "Verification failed: $Label" }
    $script:passed++
    Write-Host "$Label : PASSED" -ForegroundColor Green
}
function Get-AwsJson([string[]]$Arguments) {
    $raw = & aws @Arguments --region $region --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "AWS read failed: $($Arguments[0]) $($Arguments[1])" }
    return (($raw -join "`n") | ConvertFrom-Json)
}
function Test-Set($Actual, $ExpectedValues) {
    $a = @($Actual | Sort-Object -CaseSensitive)
    $b = @($ExpectedValues | Sort-Object -CaseSensitive)
    return (($a.Count -eq $b.Count) -and (($a -join "`n") -ceq ($b -join "`n")))
}
if ($env:AWS_PROFILE -cne 'blackarrow-lab' -or $expected -notmatch '^\d{12}$') {
    throw 'Restore the authorized lab profile and independently verified expected account ID.'
}
$identity = Get-AwsJson @('sts','get-caller-identity')
Assert-Check ($identity.Account -ceq $expected) 'AWS account'
Push-Location (Join-Path $root 'terraform/environments/dev')
try {
    $workspace = & terraform workspace show
    if ($LASTEXITCODE -ne 0) { throw 'Unable to read workspace.' }
    Assert-Check (($workspace -join '').Trim() -ceq 'default') 'Terraform workspace'
    $raw = & terraform output -json
    if ($LASTEXITCODE -ne 0) { throw 'Unable to read Terraform outputs.' }
    $tf = ($raw -join "`n") | ConvertFrom-Json
} finally { Pop-Location }
$functionArn = "arn:aws:lambda:${region}:${expected}:function:${prefix}"
$groupArn = "arn:aws:scheduler:${region}:${expected}:schedule-group/${prefix}"
$scheduleArn = "arn:aws:scheduler:${region}:${expected}:schedule/${prefix}/${prefix}-daily"
$roleName = "${prefix}-scheduler-role"
$roleArn = "arn:aws:iam::${expected}:role/${roleName}"
$deliveryArn = "arn:aws:sqs:${region}:${expected}:${prefix}-scheduler-dlq"
$failureArn = "arn:aws:sqs:${region}:${expected}:${prefix}-lambda-failure"
Assert-Check ($tf.lambda_function_arn.value -ceq $functionArn -and $tf.scheduler_schedule_group_arn.value -ceq $groupArn -and $tf.scheduler_schedule_arn.value -ceq $scheduleArn -and $tf.scheduler_role_arn.value -ceq $roleArn -and $tf.scheduler_dlq_arn.value -ceq $deliveryArn -and $tf.lambda_failure_queue_arn.value -ceq $failureArn -and $tf.scheduler_schedule_state.value -ceq 'DISABLED') 'Terraform output identity and disabled state'
$group = Get-AwsJson @('scheduler','get-schedule-group','--name',$prefix)
Assert-Check ($group.Arn -ceq $groupArn -and $group.State -ceq 'ACTIVE') 'Schedule group identity and readiness'
$s = Get-AwsJson @('scheduler','get-schedule','--name',"${prefix}-daily",'--group-name',$prefix)
Assert-Check ($s.Arn -ceq $scheduleArn -and $s.State -ceq 'DISABLED' -and $s.ScheduleExpression -ceq 'cron(0 6 * * ? *)' -and $s.ScheduleExpressionTimezone -ceq 'America/Chicago' -and $s.FlexibleTimeWindow.Mode -ceq 'OFF') 'Daily schedule disabled, timing and flexible window'
Assert-Check ($s.Target.Arn -ceq $functionArn -and $s.Target.RoleArn -ceq $roleArn -and $s.Target.DeadLetterConfig.Arn -ceq $deliveryArn) 'Scheduler target, role and delivery DLQ'
Assert-Check ($s.Target.RetryPolicy.MaximumRetryAttempts -eq 2 -and $s.Target.RetryPolicy.MaximumEventAgeInSeconds -eq 3600) 'Scheduler retry settings'
$p = $s.Target.Input | ConvertFrom-Json
Assert-Check ($p.source -ceq 'blackarrow.scheduler' -and $p.trigger -ceq 'scheduled' -and $p.schedule_arn -ceq '<aws.scheduler.schedule-arn>' -and $p.scheduled_time -ceq '<aws.scheduler.scheduled-time>' -and $p.execution_id -ceq '<aws.scheduler.execution-id>' -and $p.attempt_number -ceq '<aws.scheduler.attempt-number>' -and (Test-Set @($p.PSObject.Properties.Name) @('source','trigger','schedule_arn','scheduled_time','execution_id','attempt_number'))) 'Scheduler context payload template'
$r = (Get-AwsJson @('iam','get-role','--role-name',$roleName)).Role
$t = @($r.AssumeRolePolicyDocument.Statement)
Assert-Check ($r.Arn -ceq $roleArn -and $t.Count -eq 1 -and $t[0].Effect -ceq 'Allow' -and (Test-Set @($t[0].Action) @('sts:AssumeRole')) -and (Test-Set @($t[0].Principal.Service) @('scheduler.amazonaws.com')) -and (Test-Set @($t[0].Principal.PSObject.Properties.Name) @('Service'))) 'Scheduler service trust'
Assert-Check ($t[0].Condition.StringEquals.'aws:SourceAccount' -ceq $expected -and $t[0].Condition.ArnEquals.'aws:SourceArn' -ceq $groupArn -and (Test-Set @($t[0].Condition.PSObject.Properties.Name) @('StringEquals','ArnEquals')) -and (Test-Set @($t[0].Condition.StringEquals.PSObject.Properties.Name) @('aws:SourceAccount')) -and (Test-Set @($t[0].Condition.ArnEquals.PSObject.Properties.Name) @('aws:SourceArn'))) 'Scheduler trust restricted to account and schedule group'
$inline = Get-AwsJson @('iam','list-role-policies','--role-name',$roleName)
$attached = Get-AwsJson @('iam','list-attached-role-policies','--role-name',$roleName)
$policyName = "${prefix}-scheduler-policy"
Assert-Check ((Test-Set @($inline.PolicyNames) @($policyName)) -and @($attached.AttachedPolicies).Count -eq 0) 'Scheduler exact inline policy and no managed policy attachments'
$policy = (Get-AwsJson @('iam','get-role-policy','--role-name',$roleName,'--policy-name',$policyName)).PolicyDocument
Assert-Check (Test-Set @($policy.Statement.Sid) @('InvokeInventoryLambda','PublishSchedulerDeliveryFailure')) 'Scheduler policy exact statement set'
foreach ($item in @(@{Sid='InvokeInventoryLambda';Action='lambda:InvokeFunction';Resource=$functionArn},@{Sid='PublishSchedulerDeliveryFailure';Action='sqs:SendMessage';Resource=$deliveryArn})) {
    $st = @($policy.Statement | Where-Object { $_.Sid -ceq $item.Sid })
    Assert-Check ($st.Count -eq 1 -and $st[0].Effect -ceq 'Allow' -and (Test-Set @($st[0].Action) @($item.Action)) -and (Test-Set @($st[0].Resource) @($item.Resource)) -and (Test-Set @($st[0].PSObject.Properties.Name) @('Sid','Effect','Action','Resource'))) "Scheduler policy $($item.Sid) exact action and resource"
}
$queueSummary = @()
foreach ($q in @(@{Name="${prefix}-scheduler-dlq";Arn=$deliveryArn;Label='Scheduler DLQ';Output=$tf.scheduler_dlq_url.value},@{Name="${prefix}-lambda-failure";Arn=$failureArn;Label='Lambda failure queue';Output=$tf.lambda_failure_queue_url.value})) {
    $url = (Get-AwsJson @('sqs','get-queue-url','--queue-name',$q.Name,'--queue-owner-aws-account-id',$expected)).QueueUrl
    Assert-Check ($url -ceq $q.Output) "$($q.Label) URL matches Terraform"
    $a = (Get-AwsJson @('sqs','get-queue-attributes','--queue-url',$url,'--attribute-names','All')).Attributes
    Assert-Check ($a.QueueArn -ceq $q.Arn -and $a.SqsManagedSseEnabled -eq 'true' -and -not $a.KmsMasterKeyId -and $a.FifoQueue -ne 'true') "$($q.Label) standard queue and SSE-SQS"
    Assert-Check ($a.MessageRetentionPeriod -eq '1209600' -and $a.VisibilityTimeout -eq '30' -and $a.ReceiveMessageWaitTimeSeconds -eq '20') "$($q.Label) retention, visibility and long polling"
    $qp = $a.Policy | ConvertFrom-Json
    $st = @($qp.Statement)
    $principal = $st[0].Principal
    $allPrincipal = ($principal -is [string] -and $principal -ceq '*') -or ((Test-Set @($principal.PSObject.Properties.Name) @('AWS')) -and (Test-Set @($principal.AWS) @('*')))
    Assert-Check ($st.Count -eq 1 -and $st[0].Sid -ceq 'DenyInsecureTransport' -and $st[0].Effect -ceq 'Deny' -and $allPrincipal -and (Test-Set @($st[0].Action) @('sqs:*')) -and (Test-Set @($st[0].Resource) @($q.Arn)) -and $st[0].Condition.Bool.'aws:SecureTransport' -eq 'false' -and (Test-Set @($st[0].Condition.PSObject.Properties.Name) @('Bool')) -and (Test-Set @($st[0].Condition.Bool.PSObject.Properties.Name) @('aws:SecureTransport'))) "$($q.Label) deny insecure transport only"
    $queueSummary += [pscustomobject]@{Queue=$q.Label;Visible=$a.ApproximateNumberOfMessages;InFlight=$a.ApproximateNumberOfMessagesNotVisible;Delayed=$a.ApproximateNumberOfMessagesDelayed}
}
$f = Get-AwsJson @('lambda','get-function-event-invoke-config','--function-name',$prefix)
Assert-Check ($f.MaximumRetryAttempts -eq 2 -and $f.MaximumEventAgeInSeconds -eq 3600 -and $f.DestinationConfig.OnFailure.Destination -ceq $failureArn -and -not $f.DestinationConfig.OnSuccess.Destination) 'Lambda async retries, event age and failure destination'
$c = Get-AwsJson @('lambda','get-function-configuration','--function-name',$prefix)
Assert-Check ($c.State -ceq 'Active' -and $c.LastUpdateStatus -ceq 'Successful' -and $c.FunctionArn -ceq $functionArn -and $c.CodeSha256 -ceq $tf.deployment_package_hash.value) 'Lambda readiness and deployed package hash'
$queueSummary | Format-Table -AutoSize
Write-Host 'Queue message counts are approximate; no messages were received or deleted.'
Write-Host "Checks passed: $script:passed"
Write-Host 'Phase 13.12A Scheduler configuration verification: PASSED' -ForegroundColor Green
