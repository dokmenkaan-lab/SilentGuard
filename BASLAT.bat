@echo off
chcp 65001 >nul
setlocal EnableExtensions
set "ROOT=%~dp0"
cd /d "%ROOT%"

if not exist ".venv\Scripts\python.exe" (
  echo [HATA] .venv bulunamadi. Once KURULUM.bat calistirin.
  exit /b 1
)

if not exist "models\audio_classifier.joblib" (
  echo [UYARI] models\audio_classifier.joblib bulunamadi.
)
if not exist "models\wesad_rf.joblib" (
  echo [UYARI] models\wesad_rf.joblib bulunamadi.
)

set "SG_PORT=8000"
netstat -ano | findstr ":%SG_PORT% " | findstr "LISTENING" >nul 2>&1
if not errorlevel 1 (
  echo [UYARI] Port %SG_PORT% kullanimda gorunuyor. .env icinden SILENTGUARD_PORT degistirebilirsiniz.
)

echo ==================================================
echo   SilentGuard Baslatiliyor: http://127.0.0.1:%SG_PORT%
echo   Durdurmak icin Ctrl+C kullanin.
echo ==================================================
".venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port %SG_PORT%
