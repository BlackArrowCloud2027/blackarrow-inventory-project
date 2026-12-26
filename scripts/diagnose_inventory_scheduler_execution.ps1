# Read-only diagnostic for an existing one-time Scheduler execution.
# Run from repository root. No cloud changes or new invocations.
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
$success = @($execution | Where-Object { $_.message -match 'Lambda execution completed\s*\|\s*Status:\s*SUCCESS\s*\|\s*Reports:\s*11\b' })
$collectorSuccess = @($execution | Where-Object { $_.message -match 'collector completed\s*\|.*Status:\s*SUCCESS\b' })
$collectorFailed = @($execution | Where-Object { $_.message -match 'collector completed\s*\|.*Status:\s*FAILED\b' })
# Report counts rather than assuming missing informational logs mean failure.
$system = @($execution | Where-Object { $_.message -match '^(START|END|REPORT)\s+RequestId:' })
$appEvents = @($execution | Where-Object { $_.message -notmatch '^(START|END|REPORT)\s+RequestId:' })
$warningEvents = @($appEvents | Where-Object { $_.message -match '(?i)(?:\[WARN(?:ING)?\]|\|\s*WARN(?:ING)?\s*\|)' })
$errorEvents = @($appEvents | Where-Object { $_.message -match '(?i)(?:\[ERROR\]|\|\s*ERROR\s*\|)' })
$reportStatusMatch = [regex]::Match([string]$reports[0].message,'\bStatus:\s*([A-Za-z_-]+)')
$reportStatus = if ($reportStatusMatch.Success) { $reportStatusMatch.Groups[1].Value } else { 'Not present' }
[PSCustomObject]@{
    MatchedSystemEvents = $system.Count
    OtherLogEvents = $appEvents.Count
    SuccessCompletionMessages = $success.Count
    SuccessfulCollectorMessages = $collectorSuccess.Count
    FailedCollectorMessages = $collectorFailed.Count
    WarningLogEvents = $warningEvents.Count
    ErrorLogEvents = $errorEvents.Count
    ReportStatus = $reportStatus
} | Format-List

$functionInfo = Get-AwsJson @('lambda','get-function-configuration','--function-name',$functionName)
[PSCustomObject]@{
    LogFormat = $functionInfo.LoggingConfig.LogFormat
    ApplicationLogLevel = if ($functionInfo.LoggingConfig.ApplicationLogLevel) { $functionInfo.LoggingConfig.ApplicationLogLevel } else { 'Not returned' }
    SystemLogLevel = if ($functionInfo.LoggingConfig.SystemLogLevel) { $functionInfo.LoggingConfig.SystemLogLevel } else { 'Not returned' }
} | Format-List

# Independently check the report set in the same matched invocation window.
$bucket = Get-TfOutput 'report_bucket_name'
$prefix = Get-TfOutput 'report_prefix'
Assert-Check ($prefix -ceq 'inventory') 'Report prefix identity'
$base = @('--bucket',$bucket,'--expected-bucket-owner',$account)
$listing = Get-AwsJson (@('s3api','list-objects-v2') + $base + @('--prefix',"$prefix/"))
$runStart = [DateTimeOffset]::FromUnixTimeMilliseconds([long]$starts[0].timestamp)
$runEnd = [DateTimeOffset]::FromUnixTimeMilliseconds([long]$reports[0].timestamp)
$newObjects = @($listing.Contents | Where-Object { $_ -and [DateTimeOffset]$_.LastModified -ge $runStart.AddSeconds(-2) -and [DateTimeOffset]$_.LastModified -le $runEnd.AddSeconds(2) })
$manifests = @($newObjects | Where-Object { $_.Key -cmatch '^inventory/[^/]+/_manifest\.json$' })
[PSCustomObject]@{ NewObjectsInExecutionWindow=$newObjects.Count; NewManifests=$manifests.Count } | Format-List
if ($manifests.Count -ne 1) { Write-Host 'No unique matching manifest. Do not select a different run or invoke Lambda again.'; return }
$manifestKey = [string]$manifests[0].Key
$runPrefix = $manifestKey.Substring(0,$manifestKey.Length - '_manifest.json'.Length)
$runObjects = @((Get-AwsJson (@('s3api','list-objects-v2') + $base + @('--prefix',$runPrefix))).Contents | Where-Object { $_ })
$tmp = [IO.Path]::GetTempFileName()
try {
    $null = Get-AwsJson (@('s3api','get-object') + $base + @('--key',$manifestKey,$tmp))
    $manifest = Get-Content -LiteralPath $tmp -Raw | ConvertFrom-Json
    $safePublication = if ($manifest.publication_status -ceq 'COMPLETE') { 'COMPLETE' } else { 'Other or missing' }
    $safeInventory = if ($manifest.inventory_status -cin @('SUCCESS','PARTIAL','FAILED')) { $manifest.inventory_status } else { 'Other or missing' }
    [PSCustomObject]@{ PublicationStatus=$safePublication; InventoryStatus=$safeInventory; ManifestReportCount=$manifest.report_count; ObjectsInRun=$runObjects.Count } | Format-List
    $coverageKey = $runPrefix + 'scan_coverage.csv'
    if (@($runObjects | Where-Object Key -ceq $coverageKey).Count -eq 1) {
        $null = Get-AwsJson (@('s3api','get-object') + $base + @('--key',$coverageKey,$tmp))
        $rows = @(Import-Csv -LiteralPath $tmp)
        Write-Host "Coverage CSV rows: $($rows.Count)"
        if ($rows.Count -gt 0) {
            $columns = @($rows[0].PSObject.Properties.Name)
            Write-Host ('Coverage CSV columns: ' + ($columns -join ', '))
            if (($columns -contains 'service') -and ($columns -contains 'region') -and ($columns -contains 'status')) {
                $safeRows = @($rows | Where-Object { $_.service -match '^(EC2|EBS|RDS|S3)$' -and $_.region -match '^[a-z]{2}-[a-z0-9-]+-\d+$' -and $_.status -match '^(SUCCESS|FAILED|PARTIAL)$' })
                $safeRows | Select-Object service,region,status | Format-Table -AutoSize
                Write-Host "Coverage rows with recognized service, region and status: $($safeRows.Count)"
            }
        }
    } else { Write-Host 'Coverage CSV not found in matched run.' }
    $coverageJsonKey = $runPrefix + 'scan_coverage.json'
    if (@($runObjects | Where-Object Key -ceq $coverageJsonKey).Count -eq 1) {
        $null = Get-AwsJson (@('s3api','get-object') + $base + @('--key',$coverageJsonKey,$tmp))
        $coverage = Get-Content -LiteralPath $tmp -Raw | ConvertFrom-Json
        Write-Host ('Coverage JSON top-level fields: ' + ($coverage.PSObject.Properties.Name -join ', '))
    }
} finally { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }
Write-Host 'Read-only diagnosis complete. No success assertion was bypassed; full verification remains pending.'
