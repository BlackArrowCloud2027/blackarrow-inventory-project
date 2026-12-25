# Read-only verification of the S3 report set from a saved Lambda invocation.
# Save this file in the repository's scripts directory.
param([string]$RunDirectory)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$expected = $env:TF_VAR_expected_account_id
if ($env:AWS_PROFILE -ne 'blackarrow-lab' -or $expected -notmatch '^\d{12}$') {
    throw 'Restore the authorized lab profile and independently verified expected account ID.'
}
$account = aws sts get-caller-identity --query Account --output text --no-cli-pager
if ($LASTEXITCODE -ne 0 -or $account -ne $expected) { throw 'AWS account verification failed.' }
Push-Location (Join-Path $root 'terraform/environments/dev')
try {
    $workspace = terraform workspace show
    if ($LASTEXITCODE -ne 0 -or $workspace -ne 'default') { throw 'Unexpected Terraform workspace.' }
    $bucket = terraform output -raw report_bucket_name
    if ($LASTEXITCODE -ne 0 -or -not $bucket) { throw 'Report bucket output unavailable.' }
    $prefix = terraform output -raw report_prefix
    if ($LASTEXITCODE -ne 0 -or $prefix -cne 'inventory') { throw 'Unexpected report prefix.' }
} finally { Pop-Location }

$invocations = (Resolve-Path (Join-Path $root 'build/invocations')).Path
if (-not $RunDirectory) {
    $latest = Get-ChildItem -LiteralPath $invocations -Directory | Sort-Object Name -Descending | Select-Object -First 1
    if (-not $latest) { throw 'No saved invocation directory found.' }
    $RunDirectory = $latest.FullName
}
$runDir = (Resolve-Path -LiteralPath $RunDirectory).Path
if (-not $runDir.StartsWith($invocations + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Select a saved invocation directory under build/invocations.'
}
$meta = Get-Content -LiteralPath (Join-Path $runDir 'metadata.json') -Raw | ConvertFrom-Json
$result = Get-Content -LiteralPath (Join-Path $runDir 'response.json') -Raw | ConvertFrom-Json
if ($meta.StatusCode -ne 200 -or $meta.FunctionError -or $result.status -cne 'SUCCESS' -or
    $result.schema_version -ne '1.1' -or $result.total_scans -ne 10 -or
    $result.successful_scans -ne 10 -or $result.failed_scans -ne 0) {
    throw 'Saved invocation does not meet the successful development scan criteria.'
}
if (@(Compare-Object @('us-east-1','us-east-2','us-west-2') @($result.selected_regions)).Count -ne 0) {
    throw 'Saved invocation region scope differs from the expected configuration.'
}

# Find the exact manifest key in the saved response without assuming a field name.
function Get-StringValues($Value) {
    if ($null -eq $Value) { return }
    if ($Value -is [string]) { $Value; return }
    if ($Value -is [System.Collections.IDictionary]) {
        foreach ($v in $Value.Values) { Get-StringValues $v }
    } elseif ($Value -is [System.Collections.IEnumerable]) {
        foreach ($v in $Value) { Get-StringValues $v }
    } elseif ($Value -is [PSCustomObject]) {
        foreach ($p in $Value.PSObject.Properties) { Get-StringValues $p.Value }
    }
}
$manifestKeys = @(Get-StringValues $result | ForEach-Object {
    $value = $_
    $uriPrefix = "s3://$bucket/"
    if ($value.StartsWith($uriPrefix, [StringComparison]::Ordinal)) { $value = $value.Substring($uriPrefix.Length) }
    if ($value -cmatch '^inventory/[^/]+/_manifest\.json$') { $value }
} | Sort-Object -Unique)
if ($manifestKeys.Count -ne 1) {
    Write-Host ('Response field names: ' + ($result.PSObject.Properties.Name -join ', '))
    throw 'Could not identify exactly one manifest key from this invocation. Do not select an unrelated S3 report set.'
}
$manifestKey = $manifestKeys[0]
$runPrefix = $manifestKey.Substring(0, $manifestKey.Length - '_manifest.json'.Length)
$reportNames = @(
    'resource_inventory.json','resource_inventory.csv','governance_analysis.json',
    'prioritized_findings.csv','finops_opportunities.csv','tag_compliance.csv',
    'executive_summary.json','regional_analysis.json','regional_summary.csv',
    'scan_coverage.json','scan_coverage.csv'
)
$reportKeys = @($reportNames | ForEach-Object { $runPrefix + $_ })
$expectedKeys = @($reportKeys) + @($manifestKey)
function Get-AwsJson([string[]]$CommandArgs) {
    $raw = & aws @CommandArgs --region us-east-1 --output json --no-cli-pager
    if ($LASTEXITCODE -ne 0) { throw 'AWS read-only verification request failed. Inspect the local CLI error.' }
    ($raw -join "`n") | ConvertFrom-Json
}
$baseArgs = @('--bucket',$bucket,'--expected-bucket-owner',$expected)
$listing = Get-AwsJson (@('s3api','list-objects-v2') + $baseArgs + @('--prefix',$runPrefix))
$objects = @($listing.Contents | Where-Object { $null -ne $_ })
if ($objects.Count -ne 12 -or @(Compare-Object $expectedKeys @($objects.Key) -CaseSensitive).Count -ne 0) {
    throw 'S3 object set does not match the 11 expected reports and completion manifest.'
}
if (@($objects | Where-Object { $_.Size -le 0 }).Count -ne 0) { throw 'Empty S3 object detected.' }
Write-Host 'Exact S3 object set: PASSED (12 objects)' -ForegroundColor Green

$manifestFile = Join-Path $runDir 'verified_manifest.json'
$null = Get-AwsJson (@('s3api','get-object') + $baseArgs + @('--key',$manifestKey,$manifestFile))
$manifest = Get-Content -LiteralPath $manifestFile -Raw | ConvertFrom-Json
if ($manifest.publication_status -cne 'COMPLETE' -or $manifest.inventory_status -cne $result.status -or $manifest.report_count -ne 11) {
    throw 'Manifest publication status, inventory status or report count is incorrect.'
}
$entries = $manifest.objects
if ($null -eq $entries) { $entries = $manifest.object_keys }
$manifestReportKeys = @(Get-StringValues $entries | ForEach-Object {
    $value = $_
    $uriPrefix = "s3://$bucket/"
    if ($value.StartsWith($uriPrefix, [StringComparison]::Ordinal)) { $value = $value.Substring($uriPrefix.Length) }
    if ($value.StartsWith($runPrefix, [StringComparison]::Ordinal)) { $value }
} | Sort-Object -Unique)
if ($manifestReportKeys.Count -ne 11 -or @(Compare-Object $reportKeys $manifestReportKeys -CaseSensitive).Count -ne 0) {
    Write-Host ('Manifest field names: ' + ($manifest.PSObject.Properties.Name -join ', '))
    throw 'Manifest object references do not match the expected report set.'
}
Write-Host 'Manifest status, count and report references: PASSED' -ForegroundColor Green

$rows = foreach ($key in $expectedKeys) {
    $head = Get-AwsJson (@('s3api','head-object') + $baseArgs + @('--key',$key))
    $name = $key.Substring($runPrefix.Length)
    $type = if ($name.EndsWith('.json')) { 'application/json' } else { 'text/csv' }
    $listed = $objects | Where-Object { $_.Key -ceq $key }
    if ($head.ContentLength -le 0 -or $head.ContentLength -ne $listed.Size -or
        $head.ServerSideEncryption -cne 'AES256' -or ([string]$head.ContentType -split ';')[0].Trim() -cne $type) {
        throw "Unexpected size, encryption or content type for $name."
    }
    [PSCustomObject]@{ File = $name; Bytes = $head.ContentLength; Encryption = $head.ServerSideEncryption; ContentType = $type }
}
$rows | Format-Table -AutoSize
[PSCustomObject]@{
    InventoryStatus = $result.status
    PublicationStatus = $manifest.publication_status
    ReportsVerified = $reportNames.Count
    ManifestVerified = 1
    TotalObjects = $rows.Count
    TotalBytes = ($rows | Measure-Object Bytes -Sum).Sum
    EncryptedObjects = $rows.Count
} | Format-List
Write-Host 'Phase 12.11 S3 report and manifest verification: PASSED' -ForegroundColor Green
