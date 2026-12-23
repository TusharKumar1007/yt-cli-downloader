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

set "ISCC="
for %%P in (
  "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
  "C:\Program Files\Inno Setup 6\ISCC.exe"
  "%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe"
) do (
  if exist %%P set "ISCC=%%~P"
)
if not defined ISCC (
  where ISCC.exe >nul 2>&1
  if not errorlevel 1 (
    for /f "delims=" %%P in ('where ISCC.exe') do set "ISCC=%%P"
  )
)

echo.
if defined ISCC (
  echo Building installer with Inno Setup ...
  "%ISCC%" installer.iss
  if errorlevel 1 exit /b 1
  echo   Dragon_Setup.exe
) else (
  echo NOTE: Inno Setup 6 ^(ISCC.exe^) not found. Skipping Dragon_Setup.exe.
  echo       Install Inno Setup 6 and run: ISCC.exe installer.iss
)

echo.
echo Build OK
echo   dist\Dragon\Dragon.exe
echo   Dragon.zip
endlocal
