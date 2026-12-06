$ErrorActionPreference = "Stop"

$Key = Join-Path $HOME ".ssh\conoha_wing.pem"
if (-not (Test-Path $Key)) {
    $Key = Join-Path $HOME "Downloads\key-2026-11-09-16-10.pem"
}
if (-not (Test-Path $Key)) {
    $Key = "C:\Users\yusuke_tsuchiya\Downloads\key-2026-11-09-16-10.pem"
}

if (-not (Test-Path $Key)) {
    Write-Host "[ERROR] ConoHa WING SSH key not found." -ForegroundColor Red
    Write-Host "Place your key at: $HOME\.ssh\conoha_wing.pem" -ForegroundColor Yellow
    Write-Host "Or configure GitHub Actions Secret (WING_SSH_KEY) for automatic deployment." -ForegroundColor Yellow
    exit 1
}

$SshTarget = "c6891274@www1211.conoha.ne.jp"
$SshPort   = "8022"
$RemoteDir = "~/public_html/2026091711175w334chu.conohawing.com/tours"

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  ConoHa WING Tour Portal Deployment" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

Write-Host "`n[1/3] Creating remote directories..." -ForegroundColor Yellow
$MkdirCmd = "mkdir -p $RemoteDir/assets/pdf $RemoteDir/tours $RemoteDir/custom-request/data"
& ssh -i $Key -p $SshPort -o StrictHostKeyChecking=no $SshTarget $MkdirCmd
if ($LASTEXITCODE -ne 0) { throw "Failed to create remote directories." }

Write-Host "[2/3] Uploading files to ConoHa WING..." -ForegroundColor Yellow
& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "tours-portal/.htaccess" "${SshTarget}:${RemoteDir}/.htaccess"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload tours-portal/.htaccess" }

& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "tours-portal/index.html" "${SshTarget}:${RemoteDir}/index.html"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload index.html" }

& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "tours-portal/trends.html" "${SshTarget}:${RemoteDir}/trends.html"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload trends.html" }

$TourFiles = Get-ChildItem -Path "tours-portal/tours" -File
foreach ($f in $TourFiles) {
    & scp -P $SshPort -i $Key -o StrictHostKeyChecking=no $f.FullName "${SshTarget}:${RemoteDir}/tours/"
    if ($LASTEXITCODE -ne 0) { throw "Failed to upload $($f.Name)" }
}

$PdfFiles = Get-ChildItem -Path "tours-portal/assets/pdf" -File
foreach ($f in $PdfFiles) {
    & scp -P $SshPort -i $Key -o StrictHostKeyChecking=no $f.FullName "${SshTarget}:${RemoteDir}/assets/pdf/"
    if ($LASTEXITCODE -ne 0) { throw "Failed to upload $($f.Name)" }
}

$CustomReqFiles = @(
    "tours-portal/custom-request/index.php",
    "tours-portal/custom-request/config.php",
    "tours-portal/custom-request/style.css",
    "tours-portal/custom-request/.htaccess",
    "tours-portal/custom-request/.env.example"
)
foreach ($f in $CustomReqFiles) {
    & scp -P $SshPort -i $Key -o StrictHostKeyChecking=no $f "${SshTarget}:${RemoteDir}/custom-request/"
    if ($LASTEXITCODE -ne 0) { throw "Failed to upload $f" }
}

& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "tours-portal/custom-request/data/.htaccess" "${SshTarget}:${RemoteDir}/custom-request/data/.htaccess"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload data/.htaccess" }

Write-Host "[3/3] Setting remote permissions..." -ForegroundColor Yellow
$ChmodCmd = "chmod -R 755 $RemoteDir && chmod 705 $RemoteDir/custom-request/data"
& ssh -i $Key -p $SshPort -o StrictHostKeyChecking=no $SshTarget $ChmodCmd
if ($LASTEXITCODE -ne 0) { throw "Failed to set remote permissions." }

Write-Host "`n========================================================" -ForegroundColor Green
Write-Host "  [SUCCESS] Deployment to ConoHa WING completed!" -ForegroundColor Green
Write-Host "  Portal URL : https://2026091711175w334chu.conohawing.com/tours/" -ForegroundColor Green
Write-Host "  Request URL: https://2026091711175w334chu.conohawing.com/tours/custom-request/" -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green
Start-Sleep -Seconds 2
