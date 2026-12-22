@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "FFMPEG=C:\ffmpeg_for_python\ffmpeg.exe"
if not exist "%FFMPEG%" (
  echo ERROR: ffmpeg.exe was not found at:
  echo   %FFMPEG%
  echo Place ffmpeg.exe there, or edit FFMPEG in build.bat, then retry.
  exit /b 1
)

if not exist "assets\dragon.ico" (
  echo Creating assets\dragon.ico from dragon.png ...
  python scripts\make_icon.py
  if errorlevel 1 exit /b 1
)

python -m PyInstaller --noconfirm Dragon.spec
if errorlevel 1 exit /b 1

if not exist "dist\Dragon\Dragon.exe" (
  echo ERROR: dist\Dragon\Dragon.exe was not created.
  exit /b 1
)

echo Creating Dragon.zip ...
if exist Dragon.zip del /f Dragon.zip
powershell -NoProfile -Command "Compress-Archive -Path 'dist\Dragon\*' -DestinationPath 'Dragon.zip' -Force"
if errorlevel 1 exit /b 1

echo.
echo Build OK
echo   dist\Dragon\Dragon.exe
echo   Dragon.zip
endlocal
