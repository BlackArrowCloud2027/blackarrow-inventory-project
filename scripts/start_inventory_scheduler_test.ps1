# Creates one temporary, self-deleting EventBridge Scheduler test schedule.
# Run from the repository root. Does not change the permanent schedule.
[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$region = 'us-east-1'
$labProfile = 'blackarrow-lab'
$group = 'blackarrow-inventory-dev'
$dailyName = 'blackarrow-inventory-dev-daily'
$functionName = 'blackarrow-inventory-dev'

function Get-AwsJson {
    param([string[]]$Arguments)
    $result = & aws @Arguments --profile $labProfile --region $region --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "AWS CLI failed: $($Arguments[0]) $($Arguments[1])" }
    return (($result -join "`n") | ConvertFrom-Json)
}

if ($env:AWS_PROFILE -cne $labProfile -or $env:TF_VAR_expected_account_id -notmatch '^\d{12}$') {
    throw 'Authorized lab session variables are missing or incorrect.'
}
$account = (Get-AwsJson @('sts','get-caller-identity')).Account
if ($account -cne $env:TF_VAR_expected_account_id) { throw 'AWS account mismatch.' }
if (-not (Test-Path 'terraform/environments/dev/main.tf' -PathType Leaf)) { throw 'Run from the repository root.' }
$workspace = & terraform '-chdir=terraform/environments/dev' workspace show
if ($LASTEXITCODE -ne 0 -or ($workspace -join '').Trim() -cne 'default') { throw 'Unexpected Terraform workspace.' }
Write-Host 'AWS account and workspace: PASSED' -ForegroundColor Green

$daily = Get-AwsJson @('scheduler','get-schedule','--name',$dailyName,'--group-name',$group)
$functionArn = "arn:aws:lambda:${region}:${account}:function:${functionName}"
$roleArn = "arn:aws:iam::${account}:role/blackarrow-inventory-dev-scheduler-role"
$dlqArn = "arn:aws:sqs:${region}:${account}:blackarrow-inventory-dev-scheduler-dlq"
if ($daily.State -cne 'DISABLED' -or $daily.ScheduleExpression -cne 'cron(0 6 * * ? *)' -or
    $daily.ScheduleExpressionTimezone -cne 'America/Chicago' -or $daily.FlexibleTimeWindow.Mode -cne 'OFF' -or
    $daily.Target.Arn -cne $functionArn -or $daily.Target.RoleArn -cne $roleArn -or
    $daily.Target.DeadLetterConfig.Arn -cne $dlqArn -or
    $daily.Target.RetryPolicy.MaximumRetryAttempts -ne 2 -or
    $daily.Target.RetryPolicy.MaximumEventAgeInSeconds -ne 3600) {
    throw 'Permanent schedule is not at the verified baseline.'
}
$schedules = @( (Get-AwsJson @('scheduler','list-schedules','--group-name',$group)).Schedules )
if ($schedules.Count -ne 1 -or $schedules[0].Name -cne $dailyName) {
    throw 'Unexpected schedules in the group. Do not create another test.'
}
foreach ($queue in @('blackarrow-inventory-dev-scheduler-dlq','blackarrow-inventory-dev-lambda-failure')) {
    $url = (Get-AwsJson @('sqs','get-queue-url','--queue-name',$queue)).QueueUrl
    $attrs = (Get-AwsJson @('sqs','get-queue-attributes','--queue-url',$url,'--attribute-names','ApproximateNumberOfMessages','ApproximateNumberOfMessagesNotVisible','ApproximateNumberOfMessagesDelayed')).Attributes
    foreach ($key in @('ApproximateNumberOfMessages','ApproximateNumberOfMessagesNotVisible','ApproximateNumberOfMessagesDelayed')) {
        if ($null -eq $attrs.$key -or [int]$attrs.$key -ne 0) { throw 'Failure queue baseline is not zero or is unavailable.' }
    }
}
Write-Host 'Permanent schedule and approximate queue baseline: PASSED' -ForegroundColor Green

if ((Read-Host 'Type TEST to create one temporary schedule').Trim() -cne 'TEST') {
    Write-Host 'Test cancelled. No changes made.'
    return
}

$evidenceDir = Join-Path (Get-Location).Path 'build/invocations'
$null = New-Item -ItemType Directory -Path $evidenceDir -Force
$now = [DateTime]::UtcNow
$scheduled = $now.AddMinutes(4)
$scheduled = $scheduled.AddTicks(-($scheduled.Ticks % [TimeSpan]::TicksPerMinute))
$stamp = $now.ToString('yyyyMMddTHHmmssZ', [Globalization.CultureInfo]::InvariantCulture)
$testName = "blackarrow-inventory-dev-test-$stamp"
$expression = 'at(' + $scheduled.ToString('yyyy-MM-ddTHH:mm:ss', [Globalization.CultureInfo]::InvariantCulture) + ')'
$metadataPath = Join-Path $evidenceDir "scheduler-test-$stamp.json"
$metadata = [ordered]@{
    TestScheduleName = $testName
    ScheduleGroup = $group
    FunctionName = $functionName
    WindowStartUtc = $now.ToString('o')
    ScheduledTimeUtc = $scheduled.ToString('o')
    ScheduleExpression = $expression
    PermanentScheduleState = 'DISABLED'
    CreationConfirmed = $false
}
# Keep a recovery record even if the CLI response is lost.
$metadata | ConvertTo-Json | Set-Content -LiteralPath $metadataPath -Encoding ASCII

$request = @{
    Name = $testName
    GroupName = $group
    Description = 'Controlled Black Arrow inventory integration test'
    ScheduleExpression = $expression
    ScheduleExpressionTimezone = 'UTC'
    State = 'ENABLED'
    ActionAfterCompletion = 'DELETE'
    FlexibleTimeWindow = @{ Mode = 'OFF' }
    ClientToken = [Guid]::NewGuid().ToString()
    Target = @{
        Arn = $functionArn
        RoleArn = $roleArn
        DeadLetterConfig = @{ Arn = $dlqArn }
        RetryPolicy = @{ MaximumRetryAttempts = 2; MaximumEventAgeInSeconds = 3600 }
        Input = $daily.Target.Input
    }
}
$tempFile = [IO.Path]::GetTempFileName()
try {
    $request | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath $tempFile -Encoding ASCII
    $result = Get-AwsJson @('scheduler','create-schedule','--cli-input-json',"file://$tempFile")
    $expectedArn = "arn:aws:scheduler:${region}:${account}:schedule/${group}/${testName}"
    if ($result.ScheduleArn -cne $expectedArn) { throw 'Create response did not match the expected schedule ARN.' }
    $metadata.CreationConfirmed = $true
    $metadata | ConvertTo-Json | Set-Content -LiteralPath $metadataPath -Encoding ASCII
    Write-Host 'Temporary schedule creation: PASSED' -ForegroundColor Green
    Write-Host "Test schedule: $testName"
    Write-Host "Scheduled UTC: $($metadata.ScheduledTimeUtc)"
    Write-Host "Scheduled local: $($scheduled.ToLocalTime().ToString('yyyy-MM-dd HH:mm:ss zzz'))"
    Write-Host 'Action after completion: DELETE'
    Write-Host 'Permanent schedule: DISABLED (not modified)'
    Write-Host "Evidence file: build/invocations/scheduler-test-$stamp.json"
} catch {
    Write-Warning "Creation may be incomplete. Inspect only $testName before retrying. Recovery record: build/invocations/scheduler-test-$stamp.json"
    throw
} finally {
    Remove-Item -LiteralPath $tempFile -Force -ErrorAction SilentlyContinue
}
