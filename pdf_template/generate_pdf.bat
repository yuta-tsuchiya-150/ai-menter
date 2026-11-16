@echo off
chcp 65001 > nul
echo ========================================================
echo   A4印刷用ツアーPDF自動生成ツール (Playwright + Jinja2)
echo ========================================================
echo.

set PYTHON_CMD="D:\Program Files\Antigravity\outband_test_tool\Data search engine\.venv\Scripts\python.exe"
if not exist %PYTHON_CMD% (
    set PYTHON_CMD=python
)

%PYTHON_CMD% "%~dp0generate_pdf.py" --data "%~dp0sample_data.json" --template "%~dp0template.html" --output "%~dp0output.pdf"

if %errorlevel% equ 0 (
    echo.
    echo ========================================================
    echo   [成功] PDFが正常に出力されました: output.pdf
    echo ========================================================
) else (
    echo.
    echo [エラー] PDF生成に失敗しました。
)
pause
