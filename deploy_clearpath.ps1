$ErrorActionPreference = "Stop"

$Key = Join-Path $HOME ".ssh\conoha_wing.pem"
if (-not (Test-Path $Key)) {
    $Key = "C:\Users\yusuke_tsuchiya\Downloads\key-2026-11-09-16-10.pem"
}
if (-not (Test-Path $Key)) {
    Write-Host "[ERROR] SSH key not found: $Key" -ForegroundColor Red
    exit 1
}

$SshTarget = "c6891274@www1211.conoha.ne.jp"
$SshPort   = "8022"
$RemoteDir = "~/public_html/clearpathjp.com"

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  ClearPath Corporate Site Deployment (clearpathjp.com)" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

Write-Host "`n[1/3] Creating remote directories..." -ForegroundColor Yellow
$MkdirCmd = "mkdir -p $RemoteDir/assets/css $RemoteDir/assets/js $RemoteDir/assets/images"
& ssh -i $Key -p $SshPort -o StrictHostKeyChecking=no $SshTarget $MkdirCmd
if ($LASTEXITCODE -ne 0) { throw "Failed to create remote directories." }

Write-Host "[2/3] Uploading ClearPath site files..." -ForegroundColor Yellow
& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "clearpath-site/index.html" "clearpath-site/privacy.html" "clearpath-site/.htaccess" "${SshTarget}:${RemoteDir}/"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload root files." }

& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "clearpath-site/assets/css/style.css" "${SshTarget}:${RemoteDir}/assets/css/style.css"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload style.css." }

& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "clearpath-site/assets/js/main.js" "${SshTarget}:${RemoteDir}/assets/js/main.js"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload main.js." }

& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "clearpath-site/assets/images/favicon.svg" "clearpath-site/assets/images/og-image.svg" "${SshTarget}:${RemoteDir}/assets/images/"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload images." }

Write-Host "[3/3] Setting permissions..." -ForegroundColor Yellow
$ChmodCmd = "chmod 755 $RemoteDir $RemoteDir/assets $RemoteDir/assets/css $RemoteDir/assets/js $RemoteDir/assets/images && chmod 644 $RemoteDir/index.html $RemoteDir/privacy.html $RemoteDir/.htaccess $RemoteDir/assets/css/style.css $RemoteDir/assets/js/main.js $RemoteDir/assets/images/*"
& ssh -i $Key -p $SshPort -o StrictHostKeyChecking=no $SshTarget $ChmodCmd
if ($LASTEXITCODE -ne 0) { throw "Failed to set permissions." }

Write-Host "`n========================================================" -ForegroundColor Green
Write-Host "  [SUCCESS] ClearPath deployed to clearpathjp.com!" -ForegroundColor Green
Write-Host "  Live URL: https://clearpathjp.com/" -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green
Start-Sleep -Seconds 2
