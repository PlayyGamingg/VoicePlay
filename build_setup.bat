@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
echo ===== VOICE PLAY - TAO FILE CAI DAT =====

where python >nul 2>nul
if errorlevel 1 (
  echo [LOI] Chua co Python tren may build. Cai Python 3.10-3.12 va tick "Add Python to PATH".
  pause & exit /b 1
)

echo [1/4] Cai thu vien can thiet cho viec build...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt || (echo [LOI] pip that bai & pause & exit /b 1)

echo [2/4] Tao logo...
python make_assets.py || (pause & exit /b 1)

echo [3/4] Dong goi ung dung (PyInstaller)...
python -m PyInstaller --noconfirm --clean --windowed --name VoicePlay ^
  --icon assets\voiceplay.ico --add-data "assets;assets" ^
  --collect-all sounddevice --collect-binaries _sounddevice_data ^
  --hidden-import scipy.signal run_voiceplay.py || (echo [LOI] PyInstaller that bai & pause & exit /b 1)

echo [4/4] Tao file Setup (Inno Setup)...
set "ISCC="
for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe") do (
  if exist %%P set "ISCC=%%~P"
)
if not defined ISCC (
  echo Chua co Inno Setup, dang cai bang winget...
  winget install -e --id JRSoftware.InnoSetup --accept-package-agreements --accept-source-agreements
  for %%P in ("%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe" "%LocalAppData%\Programs\Inno Setup 6\ISCC.exe") do (
    if exist %%P set "ISCC=%%~P"
  )
)
if not defined ISCC (
  echo [LOI] Khong tim thay Inno Setup. Tai tai https://jrsoftware.org/isdl.php roi chay lai file nay.
  pause & exit /b 1
)
"%ISCC%" installer.iss || (echo [LOI] Tao Setup that bai & pause & exit /b 1)

echo.
echo ===== XONG! File cai dat: %~dp0Output\VoicePlay_Setup.exe =====
pause
