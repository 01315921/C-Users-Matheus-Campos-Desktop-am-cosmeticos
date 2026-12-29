@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================
echo   A&M COSMETICOS - Loja Virtual e Painel
echo ============================================
echo.
echo Iniciando servidor em http://127.0.0.1:5000 ...
echo Painel Administrativo: http://127.0.0.1:5000/admin
echo.
start "" "http://127.0.0.1:5000"
python app.py
pause
