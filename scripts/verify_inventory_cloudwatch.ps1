# Read-only CloudWatch verification for an existing saved Lambda invocation.
# Save under scripts/. Does not invoke Lambda or change AWS resources.
param([string]$RunDirectory)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$expected = $env:TF_VAR_expected_account_id
if ($env:AWS_PROFILE -ne 'blackarrow-lab' -or $expected -notmatch '^\d{12}$') {
    throw 'Restore the authorized lab profile and independently verified account ID.'
}
$account = aws sts get-caller-identity --query Account --output text --no-cli-pager
if ($LASTEXITCODE -ne 0 -or $account -ne $expected) { throw 'AWS account verification failed.' }
function Get-AwsJson([string[]]$CommandArgs) {
    $raw = & aws @CommandArgs --region us-east-1 --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw 'AWS read-only request failed. Inspect the CLI error locally.' }
    ($raw -join "`n") | ConvertFrom-Json
}
Push-Location (Join-Path $root 'terraform/environments/dev')
try {
    $workspace = terraform workspace show
    if ($LASTEXITCODE -ne 0 -or $workspace -ne 'default') { throw 'Unexpected Terraform workspace.' }
    $functionName = terraform output -raw lambda_function_name
    if ($LASTEXITCODE -ne 0 -or $functionName -cne 'blackarrow-inventory-dev') { throw 'Unexpected function name.' }
    $logGroup = terraform output -raw cloudwatch_log_group_name
    if ($LASTEXITCODE -ne 0 -or $logGroup -cne "/aws/lambda/$functionName") { throw 'Unexpected log group.' }
} finally { Pop-Location }
$invocations = (Resolve-Path (Join-Path $root 'build/invocations')).Path
if (-not $RunDirectory) {
    $latest = Get-ChildItem -LiteralPath $invocations -Directory | Sort-Object Name -Descending | Select-Object -First 1
    if (-not $latest) { throw 'No saved invocation directory found.' }
    $RunDirectory = $latest.FullName
}
$runDir = (Resolve-Path -LiteralPath $RunDirectory).Path
if (-not $runDir.StartsWith($invocations + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Select an invocation directory under build/invocations.'
}
$meta = Get-Content -LiteralPath (Join-Path $runDir 'metadata.json') -Raw | ConvertFrom-Json
$result = Get-Content -LiteralPath (Join-Path $runDir 'response.json') -Raw | ConvertFrom-Json
if ($meta.StatusCode -ne 200 -or $meta.FunctionError -or $result.status -cne 'SUCCESS' -or
    $result.total_scans -ne 10 -or $result.successful_scans -ne 10 -or $result.failed_scans -ne 0) {
    throw 'Saved invocation does not meet the successful scan criteria.'
}
# The invocation script names directories using a UTC timestamp before sending the request.
$stampMatch = [regex]::Match((Split-Path -Leaf $runDir), '^\d{8}T\d{9}Z(?=-)')
if (-not $stampMatch.Success) { throw 'Cannot determine invocation time from the saved directory.' }
$started = [DateTimeOffset]::ParseExact($stampMatch.Value, "yyyyMMdd'T'HHmmssfff'Z'", [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::AssumeUniversal)
$requestIds = @()
foreach ($field in @('request_id','aws_request_id','lambda_request_id','requestId','awsRequestId')) {
    $p = $result.PSObject.Properties[$field]
    if ($p -and $p.Value -is [string] -and $p.Value -match '^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$') { $requestIds += $p.Value }
}
$requestIds = @($requestIds | Sort-Object -Unique)
if ($requestIds.Count -ne 1) {
    Write-Host ('Response field names: ' + ($result.PSObject.Properties.Name -join ', '))
    throw 'Cannot uniquely match the saved request ID. Do not select an unrelated log event.'
}
$id = [regex]::Escape($requestIds[0])
$fromMs = $started.AddMinutes(-1).ToUnixTimeMilliseconds()
$toMs = $started.AddMinutes(10).ToUnixTimeMilliseconds()
$logs = Get-AwsJson @('logs','filter-log-events','--log-group-name',$logGroup,'--start-time',"$fromMs",'--end-time',"$toMs")
$starts = @($logs.events | Where-Object { $_.message -match "^START\s+RequestId:\s+$id(?:\s|$)" })
$ends = @($logs.events | Where-Object { $_.message -match "^END\s+RequestId:\s+$id(?:\s|$)" })
$reports = @($logs.events | Where-Object { $_.message -match "^REPORT\s+RequestId:\s+$id(?:\s|$)" })
if ($starts.Count -ne 1 -or $ends.Count -ne 1 -or $reports.Count -ne 1) { throw 'Expected exactly one START, END and REPORT for the saved invocation.' }
if ($starts[0].logStreamName -cne $reports[0].logStreamName -or $ends[0].logStreamName -cne $reports[0].logStreamName -or
    $starts[0].timestamp -gt $ends[0].timestamp -or $ends[0].timestamp -gt $reports[0].timestamp) {
    throw 'Invocation log stream or timestamp sequence is inconsistent.'
}
$msg = [string]$reports[0].message
$m = [regex]::Match($msg, 'Duration:\s*(?<duration>[\d.]+)\s*ms\s+Billed Duration:\s*(?<billed>\d+)\s*ms\s+Memory Size:\s*(?<memory>\d+)\s*MB\s+Max Memory Used:\s*(?<used>\d+)\s*MB')
if (-not $m.Success) { throw 'Unexpected Lambda REPORT format; inspect the matching REPORT locally.' }
$culture = [Globalization.CultureInfo]::InvariantCulture
$duration = [double]::Parse($m.Groups['duration'].Value,$culture)
$billed = [int]$m.Groups['billed'].Value
$memory = [int]$m.Groups['memory'].Value
$used = [int]$m.Groups['used'].Value
if ($duration -le 0 -or $billed -le 0 -or $memory -ne 512 -or $used -le 0 -or $used -gt $memory -or $duration -ge 300000) { throw 'Unexpected runtime or memory values.' }
if ($msg -match '\bStatus:\s*(?<status>\S+)' -and $Matches.status -ne 'success') { throw 'Lambda REPORT contains a non-success status.' }
$init = [regex]::Match($msg, 'Init Duration:\s*([\d.]+)\s*ms')
$initMs = if ($init.Success) { [double]::Parse($init.Groups[1].Value,$culture) } else { $null }
Write-Host 'Matching START, END and REPORT log events: PASSED' -ForegroundColor Green
$groupInfo = Get-AwsJson @('logs','describe-log-groups','--log-group-name-prefix',$logGroup)
$groups = @($groupInfo.logGroups | Where-Object { $_.logGroupName -ceq $logGroup })
if ($groups.Count -ne 1 -or $groups[0].retentionInDays -ne 30) { throw 'Unexpected CloudWatch log retention.' }
Write-Host 'CloudWatch log retention (30 days): PASSED' -ForegroundColor Green
$specs = @(
    @{Suffix='duration'; Metric='Duration'; Statistic='Maximum'; Threshold=240000},
    @{Suffix='errors'; Metric='Errors'; Statistic='Sum'; Threshold=1},
    @{Suffix='throttles'; Metric='Throttles'; Statistic='Sum'; Threshold=1}
)
$names = @($specs | ForEach-Object { "$functionName-$($_.Suffix)" })
$alarmData = Get-AwsJson (@('cloudwatch','describe-alarms','--alarm-names') + $names)
$alarms = @($alarmData.MetricAlarms | Where-Object { $null -ne $_ })
if ($alarms.Count -ne 3) { throw 'Expected three CloudWatch metric alarms.' }
$alarmSummary = foreach ($spec in $specs) {
    $found = @($alarms | Where-Object { $_.AlarmName -ceq "$functionName-$($spec.Suffix)" })
    if ($found.Count -ne 1) { throw 'Expected alarm is missing.' }
    $a = $found[0]
    $dims = @($a.Dimensions)
    if ($a.Namespace -cne 'AWS/Lambda' -or $a.MetricName -cne $spec.Metric -or $a.Statistic -cne $spec.Statistic -or
        $a.Threshold -ne $spec.Threshold -or $a.Period -ne 60 -or $a.EvaluationPeriods -ne 1 -or $a.DatapointsToAlarm -ne 1 -or
        $a.ComparisonOperator -cne 'GreaterThanOrEqualToThreshold' -or $a.TreatMissingData -cne 'notBreaching' -or
        $a.ActionsEnabled -ne $false -or @($a.AlarmActions | Where-Object { $_ }).Count -ne 0 -or
        $dims.Count -ne 1 -or $dims[0].Name -cne 'FunctionName' -or $dims[0].Value -cne $functionName) {
        throw ('Unexpected alarm configuration: ' + $spec.Suffix)
    }
    [PSCustomObject]@{ Metric=$a.MetricName; Threshold=$a.Threshold; PeriodSeconds=$a.Period; StateNow=$a.StateValue; ActionsEnabled=$a.ActionsEnabled }
}
$alarmSummary | Format-Table -AutoSize
Write-Host 'Three CloudWatch alarm configurations: PASSED' -ForegroundColor Green
# Query a minute-aligned window covering the matched invocation, including the next minute.
$startSec = [DateTimeOffset]::FromUnixTimeMilliseconds([long]$starts[0].timestamp).ToUnixTimeSeconds()
$reportSec = [DateTimeOffset]::FromUnixTimeMilliseconds([long]$reports[0].timestamp).ToUnixTimeSeconds()
$windowStart = [DateTimeOffset]::FromUnixTimeSeconds([long]([math]::Floor($startSec / 60) * 60))
$windowEnd = [DateTimeOffset]::FromUnixTimeSeconds([long]([math]::Floor($reportSec / 60) * 60 + 120))
$age = [DateTimeOffset]::UtcNow - $windowStart
if ($age.TotalDays -ge 15) { throw 'Invocation is outside the 15-day one-minute CloudWatch metric retention window.' }
$metricSummary = foreach ($metric in @('Invocations','Errors','Throttles','Duration')) {
    $stat = if ($metric -eq 'Duration') { 'Maximum' } else { 'Sum' }
    $data = Get-AwsJson @('cloudwatch','get-metric-statistics','--namespace','AWS/Lambda','--metric-name',$metric,'--dimensions',"Name=FunctionName,Value=$functionName",'--start-time',$windowStart.ToString('yyyy-MM-ddTHH:mm:ssZ'),'--end-time',$windowEnd.ToString('yyyy-MM-ddTHH:mm:ssZ'),'--period','60','--statistics',$stat)
    $points = @($data.Datapoints | Where-Object { $null -ne $_ })
    $value = $null
    if ($points.Count -gt 0) {
        $measure = if ($stat -eq 'Maximum') { $points | Measure-Object -Property Maximum -Maximum } else { $points | Measure-Object -Property Sum -Sum }
        $value = if ($stat -eq 'Maximum') { $measure.Maximum } else { $measure.Sum }
    }
    [PSCustomObject]@{Metric=$metric; Statistic=$stat; Datapoints=$points.Count; Value=$value}
}
$metricSummary | Format-Table -AutoSize
$inv = $metricSummary | Where-Object Metric -eq 'Invocations'
$err = $metricSummary | Where-Object Metric -eq 'Errors'
$throttle = $metricSummary | Where-Object Metric -eq 'Throttles'
$dur = $metricSummary | Where-Object Metric -eq 'Duration'
$metricStatus = 'REVIEW'
if ($inv.Datapoints -gt 0 -and $inv.Value -eq 1 -and $dur.Datapoints -gt 0 -and
    ($err.Datapoints -eq 0 -or $err.Value -eq 0) -and ($throttle.Datapoints -eq 0 -or $throttle.Value -eq 0)) {
    $metricStatus = 'CONSISTENT_WITH_SUCCESS'
}
$summary = [PSCustomObject]@{
    InventoryStatus=$result.status
    InventoryDurationSeconds=$result.inventory_duration_seconds
    LambdaDurationMs=$duration
    BilledDurationMs=$billed
    InitDurationMs=$initMs
    ConfiguredMemoryMB=$memory
    MaxMemoryUsedMB=$used
    MemoryUtilizationPercent=[math]::Round(100 * $used / $memory, 2)
    LogRetentionDays=30
    MatchingSystemLogEvents=3
    AlarmsVerified=3
    MetricWindowStatus=$metricStatus
}
$summary | Format-List
Write-Host 'Metrics are aggregated by function and minute, not request ID. Missing datapoints are not zero measurements.'
Write-Host 'Alarm states are current; actions are disabled by design.'
$evidence = [PSCustomObject]@{Summary=$summary; Alarms=@($alarmSummary); Metrics=@($metricSummary); MetricWindowStart=$windowStart.ToString('o'); MetricWindowEnd=$windowEnd.ToString('o')}
$evidence | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $runDir 'cloudwatch_verification.json') -Encoding UTF8
Write-Host 'Sanitized verification evidence saved under build/invocations/.'
if ($metricStatus -ne 'CONSISTENT_WITH_SUCCESS') { throw 'Logs and alarm configuration passed; aggregate metrics need review.' }
Write-Host 'Phase 12.12 CloudWatch operational verification: PASSED' -ForegroundColor Green
