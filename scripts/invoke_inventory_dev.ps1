# Manual synchronous invocation of the deployed Black Arrow lab function.
# Save in the repository's scripts directory. Raw results stay under build/.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$expected = $env:TF_VAR_expected_account_id
if ($env:AWS_PROFILE -ne 'blackarrow-lab' -or $expected -notmatch '^\d{12}$') {
    throw 'Restore the authorized lab profile and independently verified account ID.'
}
$account = aws sts get-caller-identity --query Account --output text --no-cli-pager
if ($LASTEXITCODE -ne 0 -or $account -ne $expected) { throw 'AWS account verification failed.' }
Push-Location (Join-Path $root 'terraform/environments/dev')
try {
    $workspace = terraform workspace show
    if ($LASTEXITCODE -ne 0 -or $workspace -ne 'default') { throw 'Unexpected Terraform workspace.' }
    $functionName = terraform output -raw lambda_function_name
    if ($LASTEXITCODE -ne 0 -or $functionName -ne 'blackarrow-inventory-dev') { throw 'Unexpected function name.' }
    $reportBucket = terraform output -raw report_bucket_name
    if ($LASTEXITCODE -ne 0 -or -not $reportBucket) { throw 'Report bucket output unavailable.' }
    $packageHash = terraform output -raw deployment_package_hash
    if ($LASTEXITCODE -ne 0 -or -not $packageHash) { throw 'Package hash unavailable.' }
} finally { Pop-Location }
$raw = aws lambda get-function-configuration --function-name $functionName --region us-east-1 --output json --no-cli-pager
if ($LASTEXITCODE -ne 0) { throw 'Unable to inspect Lambda configuration.' }
$config = ($raw -join "`n") | ConvertFrom-Json
$vars = $config.Environment.Variables
if ($config.State -ne 'Active' -or $config.LastUpdateStatus -ne 'Successful' -or
    $config.Runtime -ne 'python3.13' -or $config.Timeout -ne 300 -or
    $config.CodeSha256 -cne $packageHash -or
    $vars.REPORT_BUCKET -cne $reportBucket -or $vars.REPORT_PREFIX -cne 'inventory' -or
    $vars.MULTI_REGION_ENABLED -ne 'true' -or
    $vars.AWS_INCLUDED_REGIONS -ne 'us-east-1,us-east-2,us-west-2' -or
    -not [string]::IsNullOrEmpty($vars.AWS_EXCLUDED_REGIONS)) {
    throw 'Live Lambda configuration differs from the reviewed deployment.'
}
Write-Host 'AWS account, function readiness, package hash and scan scope: PASSED' -ForegroundColor Green
$approval = (Read-Host 'Run one live inventory invocation? Type INVOKE').Trim()
if ($approval -cne 'INVOKE') { throw 'Invocation cancelled.' }
$runDir = Join-Path $root ('build/invocations/' + [DateTime]::UtcNow.ToString('yyyyMMddTHHmmssfffZ') + '-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $runDir | Out-Null
$responseFile = Join-Path $runDir 'response.json'
$metadataFile = Join-Path $runDir 'metadata.json'
$oldMaxAttempts = $env:AWS_MAX_ATTEMPTS
try {
    $env:AWS_MAX_ATTEMPTS = '1'
    $metadataRaw = aws lambda invoke --function-name $functionName --region us-east-1 --invocation-type RequestResponse --cli-binary-format raw-in-base64-out --payload '{}' --cli-read-timeout 360 --output json --no-cli-pager $responseFile
    $invokeExit = $LASTEXITCODE
} finally {
    if ($null -eq $oldMaxAttempts) { Remove-Item Env:AWS_MAX_ATTEMPTS -ErrorAction SilentlyContinue }
    else { $env:AWS_MAX_ATTEMPTS = $oldMaxAttempts }
}
if ($invokeExit -ne 0) { throw 'Invocation request failed or disconnected. Check CloudWatch before retrying; execution may have occurred.' }
$metadataRaw | Set-Content -Path $metadataFile -Encoding UTF8
$metadata = ($metadataRaw -join "`n") | ConvertFrom-Json
$metadata | Select-Object StatusCode, FunctionError, ExecutedVersion | Format-List
if ($metadata.StatusCode -ne 200 -or $metadata.FunctionError) {
    throw 'Lambda invocation did not complete normally. Inspect the local response and logs; do not retry automatically.'
}
if (-not (Test-Path $responseFile -PathType Leaf)) { throw 'Missing invocation response.' }
$result = Get-Content -LiteralPath $responseFile -Raw | ConvertFrom-Json
# Only print explicitly selected non-sensitive aggregate fields when present.
$allowedFields = @('status','scan_status','inventory_status','schema_version','selected_regions','total_resources','total_findings','total_scans','successful_scans','failed_scans','scan_coverage_percent','scan_coverage_percentage','coverage_percentage','inventory_duration_seconds','duration_seconds','report_count','published_report_count','reports_published')
$summary = [ordered]@{}
foreach ($name in $allowedFields) {
    $property = $result.PSObject.Properties[$name]
    if ($null -ne $property) { $summary[$name] = $property.Value }
}
$summary | ConvertTo-Json -Depth 5
Write-Host 'Synchronous Lambda request returned without FunctionError.' -ForegroundColor Green
Write-Host 'Response and metadata saved under build/invocations/ (keep out of Git).'
Write-Host 'Application success and S3 publication still require validation.'
