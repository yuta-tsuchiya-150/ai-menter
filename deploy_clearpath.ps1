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
$OldReqDir = "~/public_html/2026091711175w334chu.conohawing.com/tours/custom-request"

Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  ClearPath Site & /tour/ Form Deployment" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan

Write-Host "`n[1/4] Creating remote directories..." -ForegroundColor Yellow
$MkdirCmd = "mkdir -p $RemoteDir/assets/css $RemoteDir/assets/js $RemoteDir/assets/images $RemoteDir/tour/data $OldReqDir"
& ssh -i $Key -p $SshPort -o StrictHostKeyChecking=no $SshTarget $MkdirCmd
if ($LASTEXITCODE -ne 0) { throw "Failed to create remote directories." }

Write-Host "[2/4] Uploading ClearPath corporate site files..." -ForegroundColor Yellow
& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "clearpath-site/index.html" "clearpath-site/privacy.html" "clearpath-site/.htaccess" "${SshTarget}:${RemoteDir}/"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload root files." }

& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "clearpath-site/assets/css/style.css" "${SshTarget}:${RemoteDir}/assets/css/style.css"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload style.css." }

& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "clearpath-site/assets/js/main.js" "${SshTarget}:${RemoteDir}/assets/js/main.js"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload main.js." }

& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "clearpath-site/assets/images/favicon.svg" "clearpath-site/assets/images/og-image.svg" "${SshTarget}:${RemoteDir}/assets/images/"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload images." }

Write-Host "[3/4] Uploading /tour/ custom request form & legacy 301 redirect..." -ForegroundColor Yellow
$TourReqFiles = @(
    "tours-portal/custom-request/index.php",
    "tours-portal/custom-request/config.php",
    "tours-portal/custom-request/style.css",
    "tours-portal/custom-request/.htaccess",
    "tours-portal/custom-request/.env.example"
)
foreach ($f in $TourReqFiles) {
    & scp -P $SshPort -i $Key -o StrictHostKeyChecking=no $f "${SshTarget}:${RemoteDir}/tour/"
    if ($LASTEXITCODE -ne 0) { throw "Failed to upload $f to /tour/" }
}
& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "tours-portal/custom-request/data/.htaccess" "${SshTarget}:${RemoteDir}/tour/data/.htaccess"
if ($LASTEXITCODE -ne 0) { throw "Failed to upload tour/data/.htaccess" }

# Update legacy .htaccess so old URL redirects 301 to https://clearpathjp.com/tour/
& scp -P $SshPort -i $Key -o StrictHostKeyChecking=no "tours-portal/custom-request/.htaccess" "${SshTarget}:${OldReqDir}/.htaccess"
if ($LASTEXITCODE -ne 0) { throw "Failed to update legacy .htaccess" }

Write-Host "[4/4] Setting permissions & verifying PHP syntax..." -ForegroundColor Yellow
$FinishCmd = "chmod 755 $RemoteDir $RemoteDir/assets $RemoteDir/assets/css $RemoteDir/assets/js $RemoteDir/assets/images $RemoteDir/tour && chmod 705 $RemoteDir/tour/data && chmod 644 $RemoteDir/index.html $RemoteDir/privacy.html $RemoteDir/.htaccess $RemoteDir/assets/css/style.css $RemoteDir/assets/js/main.js $RemoteDir/assets/images/* $RemoteDir/tour/index.php $RemoteDir/tour/config.php $RemoteDir/tour/style.css $RemoteDir/tour/.htaccess $RemoteDir/tour/data/.htaccess && php -l $RemoteDir/tour/config.php && php -l $RemoteDir/tour/index.php"
& ssh -i $Key -p $SshPort -o StrictHostKeyChecking=no $SshTarget $FinishCmd
if ($LASTEXITCODE -ne 0) { throw "Failed to finalize permissions or PHP lint." }

Write-Host "`n========================================================" -ForegroundColor Green
Write-Host "  [SUCCESS] ClearPath & /tour/ deployed!" -ForegroundColor Green
Write-Host "  Corporate URL : https://clearpathjp.com/" -ForegroundColor Green
Write-Host "  Tour Form URL : https://clearpathjp.com/tour/" -ForegroundColor Green
Write-Host "========================================================" -ForegroundColor Green
Start-Sleep -Seconds 2
