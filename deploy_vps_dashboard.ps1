Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  Deploy AI Agent Control Dashboard to ConoHa VPS" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "Target: root@160.251.210.49 (Port 2222)" -ForegroundColor Yellow
Write-Host "Enter ConoHa VPS root password if prompted." -ForegroundColor Gray

$remoteCmd = 'if [ -d /root/ai-menter/.git ]; then git -C /root/ai-menter pull --ff-only origin main; else git clone https://github.com/yuta-tsuchiya-150/ai-menter.git /root/ai-menter; fi && sed -i "s/\r//" /root/ai-menter/agent_dashboard/deploy/install_on_vps.sh && bash /root/ai-menter/agent_dashboard/deploy/install_on_vps.sh'

ssh -p 2222 -o StrictHostKeyChecking=no root@160.251.210.49 $remoteCmd

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n[SUCCESS] Deployment completed! Open in browser:" -ForegroundColor Green
    Write-Host "  http://160.251.210.49/agents/" -ForegroundColor Green
} else {
    Write-Host "`n[ERROR] SSH or deployment failed (exit code: $LASTEXITCODE)" -ForegroundColor Red
}
