@echo off
chcp 65001 >nul
setlocal EnableExtensions
set "ROOT=%~dp0"
cd /d "%ROOT%"

if not exist ".venv\Scripts\python.exe" (
  echo [HATA] .venv bulunamadi. Once KURULUM.bat calistirin.
  exit /b 1
)

echo ==================================================
echo   SilentGuard Sistem Testi ^(Unit + Integration^)
echo ==================================================
".venv\Scripts\python.exe" -m pytest -v tests/unit tests/integration
exit /b %errorlevel%
