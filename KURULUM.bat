@echo off
chcp 65001 >nul
setlocal EnableExtensions
set "ROOT=%~dp0"
cd /d "%ROOT%"

echo ==================================================
echo   SilentGuard - Kurulum (Team TwinCoreCrew)
echo ==================================================

python --version >nul 2>&1
if errorlevel 1 (
  echo [HATA] Python bulunamadi. Lutfen Python 3.11+ yukleyin ve PATH'e ekleyin.
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo [1/3] Sanal ortam olusturuluyor ^(.venv^)...
  python -m venv ".venv"
  if errorlevel 1 (
    echo [HATA] .venv olusturulamadi.
    exit /b 1
  )
)

echo [2/3] Bagimliliklar yukleniyor ^(requirements.txt^)...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r "requirements.txt"
if errorlevel 1 (
  echo [HATA] Bagimlilik kurulumu basarisiz oldu.
  exit /b 1
)

if not exist ".env" (
  if exist ".env.example" (
    copy /Y ".env.example" ".env" >nul
    echo [3/3] .env dosyasi .env.example sablonundan olusturuldu.
  )
)

echo.
echo [OK] Kurulum tamamlandi. Baslatmak icin BASLAT.bat dosyasini calistirin.
exit /b 0
