$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$BuildDirectory = Join-Path $ProjectRoot "build"
$PackageDirectory = Join-Path $BuildDirectory "lambda"
$ArchivePath = Join-Path $BuildDirectory "blackarrow-inventory.zip"
$RequirementsFile = Join-Path $ProjectRoot "requirements-lambda.txt"
$SourceDirectory = Join-Path $ProjectRoot "src"

Write-Host "========================================"
Write-Host "Black Arrow Lambda Build"
Write-Host "========================================"

# Verify required source files.

if (-not (Test-Path $SourceDirectory)) {
    throw "Source directory not found."
}

if (-not (Test-Path $RequirementsFile)) {
    throw "Lambda dependency file not found."
}

python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3, 13) else 1)"

if ($LASTEXITCODE -ne 0) {
    throw "Python 3.13 is required."
}

# Prepare clean build directories.

New-Item -ItemType Directory `
    -Path $BuildDirectory -Force | Out-Null

if (Test-Path $PackageDirectory) {
    Remove-Item $PackageDirectory -Recurse -Force
}

if (Test-Path $ArchivePath) {
    Remove-Item $ArchivePath -Force
}

New-Item -ItemType Directory `
    -Path $PackageDirectory -Force | Out-Null

# Install Lambda-compatible dependencies.

Write-Host "Installing Lambda dependencies..."

$pipArguments = @(
    "-m", "pip", "install",
    "--requirement", $RequirementsFile,
    "--target", $PackageDirectory,
    "--platform", "manylinux2014_x86_64",
    "--implementation", "cp",
    "--python-version", "3.13",
    "--abi", "cp313",
    "--only-binary=:all:",
    "--no-compile",
    "--no-cache-dir",
    "--disable-pip-version-check"
)

python @pipArguments

if ($LASTEXITCODE -ne 0) {
    throw "Dependency installation failed."
}

# Copy Python application source files only.

Write-Host "Copying application source..."

$DestinationSource = Join-Path $PackageDirectory "src"

Get-ChildItem $SourceDirectory -Recurse -File -Filter "*.py" |
    ForEach-Object {
        $RelativePath = $_.FullName.Substring(
            $SourceDirectory.Length + 1
        )

        $Destination = Join-Path `
            $DestinationSource $RelativePath

        $ParentDirectory = Split-Path -Parent $Destination

        New-Item -ItemType Directory `
            -Path $ParentDirectory -Force | Out-Null

        Copy-Item $_.FullName -Destination $Destination
    }

# Create and validate ZIP archive.

Write-Host "Creating Lambda deployment archive..."

$ZipScript = @'
import sys
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

package = Path(sys.argv[1])
archive = Path(sys.argv[2])

with ZipFile(archive, "w", ZIP_DEFLATED) as output:
    for file in sorted(package.rglob("*")):
        if not file.is_file():
            continue

        relative = file.relative_to(package)

        if "__pycache__" in relative.parts:
            continue

        if relative.parts[0] == "bin":
            continue

        if file.suffix in {".pyc", ".pyo"}:
            continue

        output.write(file, relative.as_posix())

required = {
    "src/lambda_handler.py",
    "src/inventory.py",
    "src/utils/s3_publisher.py",
    "boto3/__init__.py",
    "botocore/__init__.py",
    "botocore/cacert.pem",
}

with ZipFile(archive) as output:
    names = set(output.namelist())
    missing = required - names

    if missing:
        raise RuntimeError(
            f"Missing required files: {sorted(missing)}"
        )

    forbidden = {
        ".env",
        ".aws",
        ".git",
        ".venv",
        ".terraform",
        "credentials",
    }

    for name in names:
        parts = Path(name).parts

        if any(part in forbidden for part in parts):
            raise RuntimeError(
                f"Forbidden archive entry: {name}"
            )

        if name == "botocore/cacert.pem":
            certificate_bundle = output.read(name)

            if (
                b"-----BEGIN CERTIFICATE-----" not in certificate_bundle
                or b"PRIVATE KEY-----" in certificate_bundle
            ):
                raise RuntimeError(
                    "Invalid Botocore CA certificate bundle."
                )

            continue

        if name.lower().endswith(
            (
                ".tfstate",
                ".tfvars",
                ".tfplan",
                ".pem",
                ".pfx",
                ".key",
                ".pyd",
                ".dll",
            )
        ):
            raise RuntimeError(
                f"Forbidden archive entry: {name}"
            )

    if output.testzip() is not None:
        raise RuntimeError("ZIP integrity check failed.")

    total_bytes = sum(
        item.file_size for item in output.infolist()
    )

    print(f"Archive entries: {len(names)}")
    print(f"Uncompressed bytes: {total_bytes:,}")
    print("Required files: PASSED")
    print("CA certificate bundle: PASSED")
    print("Forbidden filename check: PASSED")
    print("ZIP integrity: PASSED")
'@

$ZipScript | python - $PackageDirectory $ArchivePath

if ($LASTEXITCODE -ne 0) {
    Remove-Item $ArchivePath -ErrorAction SilentlyContinue
    throw "Lambda archive creation or validation failed."
}

# Calculate SHA-256 integrity hash.

$Archive = Get-Item $ArchivePath
$Hash = Get-FileHash $ArchivePath -Algorithm SHA256

Write-Host ""
Write-Host "========================================"
Write-Host "Lambda build completed successfully"
Write-Host "========================================"

Write-Host "Archive: $($Archive.FullName)"
Write-Host "Size: $([math]::Round($Archive.Length / 1MB, 2)) MB"
Write-Host "SHA256: $($Hash.Hash)"

Write-Host "Build status: PASSED" -ForegroundColor Green