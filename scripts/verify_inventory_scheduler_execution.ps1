# Read-only AWS verification of a previously authorized one-time Scheduler test.
# Run from repository root. Writes only sanitized local evidence under build/.
[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$EvidenceFile)
$ErrorActionPreference = 'Stop'
$region = 'us-east-1'
$profile = 'blackarrow-lab'
$group = 'blackarrow-inventory-dev'
$functionName = 'blackarrow-inventory-dev'
$dailyName = "$functionName-daily"
function Get-AwsJson([string[]]$Arguments) {
    $raw = & aws @Arguments --profile $profile --region $region --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw "AWS read-only request failed: $($Arguments[0]) $($Arguments[1]). Inspect CLI error locally." }
    ($raw -join "`n") | ConvertFrom-Json
}
function Assert-Check([bool]$Condition,[string]$Label) {
    if (-not $Condition) { throw "$Label : NOT VERIFIED. Do not create another test; investigate or rerun this read-only script." }
    Write-Host "$Label : PASSED" -ForegroundColor Green
}
function Get-TfOutput([string]$Name) {
    $raw = & terraform '-chdir=terraform/environments/dev' output -raw $Name
    if ($LASTEXITCODE -ne 0 -or -not $raw) { throw "Terraform output unavailable: $Name" }
    ($raw -join '').Trim()
}
if ($env:AWS_PROFILE -cne $profile -or $env:TF_VAR_expected_account_id -notmatch '^\d{12}$') { throw 'Restore authorized lab session variables.' }
$account = (Get-AwsJson @('sts','get-caller-identity')).Account
Assert-Check ($account -ceq $env:TF_VAR_expected_account_id) 'AWS account'
$workspace = & terraform '-chdir=terraform/environments/dev' workspace show
Assert-Check ($LASTEXITCODE -eq 0 -and ($workspace -join '').Trim() -ceq 'default') 'Terraform workspace'
$evidenceRoot = (Resolve-Path 'build/invocations').Path
$path = (Resolve-Path -LiteralPath $EvidenceFile).Path
if (-not $path.StartsWith($evidenceRoot + [IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) { throw 'Select evidence under build/invocations.' }
$meta = Get-Content -LiteralPath $path -Raw | ConvertFrom-Json
Assert-Check ($meta.CreationConfirmed -eq $true -and $meta.ScheduleGroup -ceq $group -and $meta.FunctionName -ceq $functionName -and $meta.TestScheduleName -cmatch '^blackarrow-inventory-dev-test-\d{8}T\d{6}Z$' -and $meta.PermanentScheduleState -ceq 'DISABLED') 'Test creation evidence'
$scheduled = [DateTimeOffset]::Parse($meta.ScheduledTimeUtc).ToUniversalTime()
$created = [DateTimeOffset]::Parse($meta.WindowStartUtc).ToUniversalTime()
$now = [DateTimeOffset]::UtcNow
if ($now -lt $scheduled.AddMinutes(5)) { Write-Host 'PENDING: allow at least five minutes after scheduled UTC time for execution and telemetry. Rerun this read-only script later.'; return }
if ($created -gt $scheduled -or $now -gt $scheduled.AddDays(14)) { throw 'Invalid or stale test evidence window.' }
# Fixed maximum observation window covers scheduler event age plus Lambda async age,
# and Lambda timeout. Until that window ends, absence of later retries is provisional.
$deadline = $scheduled.AddMinutes(125)
$end = if ($now -lt $deadline) { $now } else { $deadline }
$daily = Get-AwsJson @('scheduler','get-schedule','--name',$dailyName,'--group-name',$group)
Assert-Check ($daily.State -ceq 'DISABLED' -and $daily.ScheduleExpression -ceq 'cron(0 6 * * ? *)' -and $daily.ScheduleExpressionTimezone -ceq 'America/Chicago') 'Permanent schedule remains disabled'
$schedules = @((Get-AwsJson @('scheduler','list-schedules','--group-name',$group)).Schedules | Where-Object { $_ })
Assert-Check ($schedules.Count -eq 1 -and $schedules[0].Name -ceq $dailyName) 'Temporary schedule absent; only daily schedule remains'
$logGroup = Get-TfOutput 'cloudwatch_log_group_name'
Assert-Check ($logGroup -ceq "/aws/lambda/$functionName") 'Log group identity'
$events = @((Get-AwsJson @('logs','filter-log-events','--log-group-name',$logGroup,'--start-time',"$($created.ToUnixTimeMilliseconds())",'--end-time',"$($end.ToUnixTimeMilliseconds())")).events | Where-Object { $_ })
$starts = @($events | Where-Object { $_.message -match '^START\s+RequestId:\s+([0-9a-f-]+)' })
Assert-Check ($starts.Count -eq 1 -and $starts[0].timestamp -ge $scheduled.ToUnixTimeMilliseconds()) 'Exactly one observed Lambda START in test window'
$requestId = [regex]::Match([string]$starts[0].message,'^START\s+RequestId:\s+([0-9a-f-]+)').Groups[1].Value
$idPattern = [regex]::Escape($requestId)
$ends = @($events | Where-Object { $_.message -match "^END\s+RequestId:\s+$idPattern(?:\s|$)" })
$reports = @($events | Where-Object { $_.message -match "^REPORT\s+RequestId:\s+$idPattern(?:\s|$)" })
Assert-Check ($ends.Count -eq 1 -and $reports.Count -eq 1 -and $starts[0].logStreamName -ceq $ends[0].logStreamName -and $starts[0].logStreamName -ceq $reports[0].logStreamName -and $starts[0].timestamp -le $ends[0].timestamp -and $ends[0].timestamp -le $reports[0].timestamp) 'Matching Lambda START END REPORT'
$execution = @($events | Where-Object { $_.logStreamName -ceq $starts[0].logStreamName -and $_.timestamp -ge $starts[0].timestamp -and $_.timestamp -le $reports[0].timestamp })
# The handler completion log is required, but collector INFO logs are not
# guaranteed to be visible. Verify collector coverage from published reports.
$success = @($execution | Where-Object { $_.message -match 'Lambda execution completed\s*\|\s*Status:\s*SUCCESS\s*\|\s*Reports:\s*11\b' })
$collectorSuccess = @($execution | Where-Object { $_.message -match 'collector completed\s*\|.*Status:\s*SUCCESS\b' })
$collectorFailed = @($execution | Where-Object { $_.message -match 'collector completed\s*\|.*Status:\s*FAILED\b' })
Assert-Check ($success.Count -eq 1 -and $collectorFailed.Count -eq 0) 'Application SUCCESS completion and no observed failed collector logs'
Write-Host "Observed successful collector log messages: $($collectorSuccess.Count) (coverage verified separately from S3)"
$runtime = [regex]::Match([string]$reports[0].message,'Duration:\s*([\d.]+)\s*ms\s+Billed Duration:\s*(\d+)\s*ms\s+Memory Size:\s*(\d+)\s*MB\s+Max Memory Used:\s*(\d+)\s*MB')
Assert-Check ($runtime.Success -and $reports[0].message -notmatch '\bStatus:\s*(?!success\b)\S+') 'Lambda runtime report'
# Report set correlation is by isolated execution window, not a logged schedule ARN.
$bucket = Get-TfOutput 'report_bucket_name'
$prefix = Get-TfOutput 'report_prefix'
Assert-Check ($prefix -ceq 'inventory') 'Report prefix identity'
$base = @('--bucket',$bucket,'--expected-bucket-owner',$account)
$listing = Get-AwsJson (@('s3api','list-objects-v2') + $base + @('--prefix',"$prefix/"))
$runStart = [DateTimeOffset]::FromUnixTimeMilliseconds([long]$starts[0].timestamp)
$runEnd = [DateTimeOffset]::FromUnixTimeMilliseconds([long]$reports[0].timestamp)
# S3 LastModified has second-level precision. Use a narrow tolerance.
$newObjects = @($listing.Contents | Where-Object { $_ -and [DateTimeOffset]$_.LastModified -ge $runStart.AddSeconds(-2) -and [DateTimeOffset]$_.LastModified -le $runEnd.AddSeconds(2) })
$manifests = @($newObjects | Where-Object { $_.Key -cmatch '^inventory/[^/]+/_manifest\.json$' })
Assert-Check ($manifests.Count -eq 1) 'Exactly one new completion manifest in matched execution window'
$manifestKey = [string]$manifests[0].Key
$runPrefix = $manifestKey.Substring(0,$manifestKey.Length - '_manifest.json'.Length)
$names = @('resource_inventory.json','resource_inventory.csv','governance_analysis.json','prioritized_findings.csv','finops_opportunities.csv','tag_compliance.csv','executive_summary.json','regional_analysis.json','regional_summary.csv','scan_coverage.json','scan_coverage.csv')
$keys = @($names | ForEach-Object { $runPrefix + $_ })
$allKeys = @($keys) + @($manifestKey)
$runObjects = @((Get-AwsJson (@('s3api','list-objects-v2') + $base + @('--prefix',$runPrefix))).Contents | Where-Object { $_ })
Assert-Check ($runObjects.Count -eq 12 -and @(Compare-Object $allKeys @($runObjects.Key) -CaseSensitive).Count -eq 0 -and $newObjects.Count -eq 12) 'Exactly eleven new reports and one manifest; no other new objects in execution window'
function Get-StringValues($Value) {
    if ($null -eq $Value) { return }
    if ($Value -is [string]) { $Value; return }
    if ($Value -is [System.Collections.IDictionary]) { foreach ($v in $Value.Values) { Get-StringValues $v } }
    elseif ($Value -is [System.Collections.IEnumerable]) { foreach ($v in $Value) { Get-StringValues $v } }
    elseif ($Value -is [PSCustomObject]) { foreach ($p in $Value.PSObject.Properties) { Get-StringValues $p.Value } }
}
$tmp = [IO.Path]::GetTempFileName()
try {
    $null = Get-AwsJson (@('s3api','get-object') + $base + @('--key',$manifestKey,$tmp))
    $manifest = Get-Content -LiteralPath $tmp -Raw | ConvertFrom-Json
    $entries = $manifest.objects
    if ($null -eq $entries) { $entries = $manifest.object_keys }
    $references = @(Get-StringValues $entries | ForEach-Object { $v = $_; if ($v.StartsWith("s3://$bucket/",[StringComparison]::Ordinal)) { $v = $v.Substring("s3://$bucket/".Length) }; if ($v.StartsWith($runPrefix,[StringComparison]::Ordinal)) { $v } } | Sort-Object -Unique)
    Assert-Check ($manifest.publication_status -ceq 'COMPLETE' -and $manifest.inventory_status -ceq 'SUCCESS' -and $manifest.report_count -eq 11 -and $references.Count -eq 11 -and @(Compare-Object $keys $references -CaseSensitive).Count -eq 0) 'Manifest COMPLETE, inventory SUCCESS and exact references'

    # Check the actual coverage report from the unique matched report set.
    $null = Get-AwsJson (@('s3api','get-object') + $base + @('--key',($runPrefix + 'scan_coverage.csv'),$tmp))
    $rows = @(Import-Csv -LiteralPath $tmp)
    Assert-Check ($rows.Count -eq 10) 'Coverage CSV contains exactly ten collector records'
    $expectedCollectors = @(foreach ($r in @('us-east-1','us-east-2','us-west-2')) {
        foreach ($c in @('EC2','EBS','RDS')) { "$c/$r/regional" }
    }; 'S3/us-east-1/account-wide')
    $actualCollectors = @($rows | ForEach-Object { "$($_.service)/$($_.region)/$($_.scope)" })
    Assert-Check (@(Compare-Object -ReferenceObject $expectedCollectors -DifferenceObject $actualCollectors -CaseSensitive).Count -eq 0) 'Coverage CSV exact regional and account-wide collector scope'
    $badRows = @($rows | Where-Object {
        $_.status -cne 'SUCCESS' -or $_.inventory_status -cne 'SUCCESS' -or
        $_.schema_version -cne '1.1' -or $_.all_collectors_succeeded -ine 'true' -or
        -not [string]::IsNullOrWhiteSpace([string]$_.error_type) -or
        -not [string]::IsNullOrWhiteSpace([string]$_.error_code)
    })
    Assert-Check ($badRows.Count -eq 0) 'Coverage CSV ten successful scans, no recorded collector errors'
    $null = Get-AwsJson (@('s3api','get-object') + $base + @('--key',($runPrefix + 'scan_coverage.json'),$tmp))
    $coverage = Get-Content -LiteralPath $tmp -Raw | ConvertFrom-Json
    Assert-Check ([string]$coverage.schema_version -ceq '1.1' -and $coverage.inventory_status -ceq 'SUCCESS' -and $coverage.all_collectors_succeeded -is [bool] -and $coverage.all_collectors_succeeded) 'Coverage JSON confirms schema and overall success'

} finally { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
$bytes = 0
foreach ($key in $allKeys) {
    $head = Get-AwsJson (@('s3api','head-object') + $base + @('--key',$key))
    $listed = $runObjects | Where-Object { $_.Key -ceq $key }
    $type = if ($key.EndsWith('.json')) { 'application/json' } else { 'text/csv' }
    if ($head.ContentLength -le 0 -or $head.ContentLength -ne $listed.Size -or $head.ServerSideEncryption -cne 'AES256' -or ([string]$head.ContentType -split ';')[0].Trim() -cne $type) { throw 'Report object metadata verification failed.' }
    $bytes += [long]$head.ContentLength
}
Write-Host 'Twelve nonempty S3 objects, encryption and content types: PASSED' -ForegroundColor Green
# CloudWatch metric data is aggregated, delayed and best effort; missing is not zero.
$metricStart = [DateTimeOffset]::FromUnixTimeSeconds([long]([math]::Floor($created.ToUnixTimeSeconds()/60)*60))
$metricEnd = [DateTimeOffset]::FromUnixTimeSeconds([long]([math]::Floor($end.ToUnixTimeSeconds()/60)*60+60))
$specs = @()
foreach ($m in @('InvocationAttemptCount','TargetErrorCount','TargetErrorThrottledCount','InvocationThrottleCount','InvocationDroppedCount','InvocationsSentToDeadLetterCount','InvocationsFailedToBeSentToDeadLetterCount')) { $specs += @{Namespace='AWS/Scheduler'; Dimension="Name=ScheduleGroup,Value=$group"; Metric=$m} }
foreach ($m in @('Invocations','Errors','Throttles','AsyncEventsDropped','DestinationDeliveryFailures')) { $specs += @{Namespace='AWS/Lambda'; Dimension="Name=FunctionName,Value=$functionName"; Metric=$m} }
$metrics = @(foreach ($spec in $specs) {
    $data = Get-AwsJson @('cloudwatch','get-metric-statistics','--namespace',$spec.Namespace,'--metric-name',$spec.Metric,'--dimensions',$spec.Dimension,'--start-time',$metricStart.ToString('yyyy-MM-ddTHH:mm:ssZ'),'--end-time',$metricEnd.ToString('yyyy-MM-ddTHH:mm:ssZ'),'--period','60','--statistics','Sum')
    $points = @($data.Datapoints | Where-Object { $_ })
    $sum = if ($points.Count) { ($points | Measure-Object Sum -Sum).Sum } else { $null }
    [PSCustomObject]@{Namespace=$spec.Namespace; Metric=$spec.Metric; Datapoints=$points.Count; Sum=$sum}
})
$metrics | Format-Table -AutoSize
$attempt = $metrics | Where-Object Metric -eq 'InvocationAttemptCount'
$invoke = $metrics | Where-Object Metric -eq 'Invocations'
$bad = @($metrics | Where-Object { $_.Metric -notin @('InvocationAttemptCount','Invocations') -and $_.Datapoints -gt 0 -and $_.Sum -gt 0 })
Assert-Check ($attempt.Datapoints -gt 0 -and $attempt.Sum -eq 1 -and $invoke.Datapoints -gt 0 -and $invoke.Sum -eq 1 -and $bad.Count -eq 0) 'Aggregate metrics consistent with one successful scheduled execution'
$queues = @(foreach ($q in @('scheduler-dlq','lambda-failure')) {
    $url = (Get-AwsJson @('sqs','get-queue-url','--queue-name',"$functionName-$q")).QueueUrl
    $a = (Get-AwsJson @('sqs','get-queue-attributes','--queue-url',$url,'--attribute-names','ApproximateNumberOfMessages','ApproximateNumberOfMessagesNotVisible','ApproximateNumberOfMessagesDelayed')).Attributes
    if ($null -eq $a.ApproximateNumberOfMessages -or $null -eq $a.ApproximateNumberOfMessagesNotVisible -or $null -eq $a.ApproximateNumberOfMessagesDelayed) { throw 'Queue attributes missing.' }
    [PSCustomObject]@{Queue=$q; Visible=[int]$a.ApproximateNumberOfMessages; InFlight=[int]$a.ApproximateNumberOfMessagesNotVisible; Delayed=[int]$a.ApproximateNumberOfMessagesDelayed}
})
$queues | Format-Table -AutoSize
Assert-Check (@($queues | Where-Object { $_.Visible -ne 0 -or $_.InFlight -ne 0 -or $_.Delayed -ne 0 }).Count -eq 0) 'No observed failure queue messages (approximate)'
$summary = [PSCustomObject]@{TestScheduleName=$meta.TestScheduleName; ScheduledUtc=$scheduled.ToString('o'); ObservedThroughUtc=$end.ToString('o'); FullRetryWindowElapsed=($now -ge $deadline); ObservedInvocations=1; CollectorCoverageSource='scan_coverage.csv'; ObservedCollectorSuccessLogs=$collectorSuccess.Count; InventoryStatus='SUCCESS'; SuccessfulScans=10; FailedScans=0; Reports=11; Manifest='COMPLETE'; EncryptedObjects=12; TotalBytes=$bytes; DurationMs=[double]::Parse($runtime.Groups[1].Value,[Globalization.CultureInfo]::InvariantCulture); BilledDurationMs=[int]$runtime.Groups[2].Value; MemoryMB=[int]$runtime.Groups[3].Value; MaxMemoryUsedMB=[int]$runtime.Groups[4].Value; TemporaryScheduleAbsent=$true; PermanentScheduleState='DISABLED'; Metrics=@($metrics); Queues=@($queues)}
$summary | Select-Object -Property * -ExcludeProperty Metrics,Queues | Format-List
$summary | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $evidenceRoot ($meta.TestScheduleName + '-verification.json')) -Encoding UTF8
Write-Host 'Sanitized evidence saved under build/invocations/.'
Write-Host 'Correlation is by isolated test window, not a logged schedule ARN; metrics are aggregate and missing error datapoints are not zero measurements.'
Write-Host 'Failure delivery was not deliberately induced. Empty queues are approximate; late retries or telemetry remain possible.'
Write-Host 'Phase 13.12C scheduled execution observation: PASSED' -ForegroundColor Green
