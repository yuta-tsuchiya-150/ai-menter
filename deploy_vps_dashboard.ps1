Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "  ConoHa VPS へ AIエージェント統制ダッシュボードをデプロイ" -ForegroundColor Cyan
Write-Host "========================================================" -ForegroundColor Cyan
Write-Host "接続先: root@160.251.210.49 (Port 2222)" -ForegroundColor Yellow
Write-Host "※ パスワード入力を求められた場合は ConoHa VPS の root パスワードを入力してください。" -ForegroundColor Gray

$remoteCmd = "if [ -d /root/ai-menter/.git ]; then git -C /root/ai-menter pull --ff-only origin main; else git clone https://github.com/yuta-tsuchiya-150/ai-menter.git /root/ai-menter; fi && sed -i 's/\r$//' /root/ai-menter/agent_dashboard/deploy/install_on_vps.sh && bash /root/ai-menter/agent_dashboard/deploy/install_on_vps.sh"

ssh -p 2222 -o StrictHostKeyChecking=no root@160.251.210.49 $remoteCmd

if ($LASTEXITCODE -eq 0) {
    Write-Host "`n[成功] デプロイが完了しました！ブラウザで以下を開いてください:" -ForegroundColor Green
    Write-Host "  http://160.251.210.49/agents/" -ForegroundColor Green
} else {
    Write-Host "`n[エラー] SSH接続またはデプロイに失敗しました (終了コード: $LASTEXITCODE)" -ForegroundColor Red
}
