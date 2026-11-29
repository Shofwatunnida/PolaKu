@echo off
REM Menjalankan server PolaKu. Cukup klik dua kali file ini.
REM - Otomatis pindah ke folder aplikasi (tidak bergantung dari mana dijalankan)
REM - Memakai Python di .venv (tempat Flask terpasang), jadi tidak perlu "activate"
REM - Membuka browser ke http://127.0.0.1:5000
REM Biarkan jendela ini TERBUKA selama memakai PolaKu. Tutup jendela / tekan Ctrl+C untuk berhenti.

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [PolaKu] Lingkungan .venv belum ada. Membuat dan memasang kebutuhan, mohon tunggu...
  python -m venv .venv
  if errorlevel 1 (
    echo [PolaKu] Gagal membuat .venv. Pastikan Python sudah terpasang: https://www.python.org/downloads/
    pause
    exit /b 1
  )
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

if not "%POLAKU_TANPA_BROWSER%"=="1" (
  start "" cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:5000"
)

echo [PolaKu] Menyalakan server... (jangan tutup jendela ini)
".venv\Scripts\python.exe" server\app.py %*

set KODE=%ERRORLEVEL%
echo.
if "%KODE%"=="0" (
  echo [PolaKu] Server berhenti.
) else (
  echo [PolaKu] Server berhenti karena GALAT ^(kode %KODE%^). Baca pesan di atas, atau buka file log-server.txt di folder ini.
)
if not "%POLAKU_TANPA_BROWSER%"=="1" pause
