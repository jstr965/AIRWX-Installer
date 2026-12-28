@echo off
setlocal EnableDelayedExpansion
title UV-5R Mini flasher setup
set "DIR=%USERPROFILE%\Downloads\UV5R-Mini-Flasher"
set "SRC=%DIR%\Open-UV5R-Mini-main"
if not exist "%DIR%" mkdir "%DIR%"

echo === 1/4 Python ===
set "PY="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not defined PY (
  py -3 --version >nul 2>&1 && set "PY=py -3"
)
if not defined PY (
  echo Installing Python 3.12 with winget...
  winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
  if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)
if not defined PY (
  echo Python could not be installed. Install it from python.org, then run this file again.
  pause & exit /b 1
)
echo Using: !PY!

echo === 2/4 pyserial ===
"!PY!" -m pip install --user --upgrade pyserial 2>nul || !PY! -m pip install --user --upgrade pyserial

echo === 3/4 Open-UV5R-Mini flasher ===
if not exist "%SRC%\tools\uv5r_flasher.py" (
  powershell -NoProfile -Command "Invoke-WebRequest 'https://github.com/MegaTheLEGEND/Open-UV5R-Mini/archive/refs/heads/main.zip' -OutFile '%DIR%\repo.zip'; Expand-Archive -Force '%DIR%\repo.zip' '%DIR%'"
)
if not exist "%SRC%\tools\uv5r_flasher.py" (
  echo Download of the flasher failed. Check your internet connection and run this file again.
  pause & exit /b 1
)
if not exist "%SRC%\firmware" mkdir "%SRC%\firmware"

echo === 4/4 Firmware files ===
for %%F in ("%USERPROFILE%\Downloads\stock-nrf-v0.27-hw1.7.ufw") do if exist "%%~F" copy /y "%%~F" "%SRC%\firmware\" >nul
for %%F in ("%USERPROFILE%\Downloads\open-uv5r-mini*.ufw") do if exist "%%~F" copy /y "%%~F" "%SRC%\" >nul

if not exist "%SRC%\firmware\stock-nrf-v0.27-hw1.7.ufw" (
  echo.
  echo MISSING: stock-nrf-v0.27-hw1.7.ufw ^(Baofeng's stock file^).
  echo Download it into your Downloads folder, then run this file again.
)
set "FW="
for %%F in ("%SRC%\open-uv5r-mini*.ufw") do set "FW=%%~F"
if not defined FW (
  echo.
  echo MISSING: your firmware build ^(open-uv5r-mini....ufw^).
  echo In the Chrome flasher tab click "Download .ufw", then run this file again.
)
if not exist "%SRC%\firmware\stock-nrf-v0.27-hw1.7.ufw" ( pause & exit /b 1 )
if not defined FW ( pause & exit /b 1 )

echo.
echo All set. Stock file and your build are in place:
echo   %SRC%\firmware\stock-nrf-v0.27-hw1.7.ufw
echo   !FW!
echo.
echo Opening the flasher window. In it, pick the stock file, your build and the CP210x port.
echo When it asks, hold PTT-B + = and switch the radio on; let go at UPDATE.
cd /d "%SRC%"
"!PY!" tools\uv5r_flasher.py 2>nul || !PY! tools\uv5r_flasher.py
pause
