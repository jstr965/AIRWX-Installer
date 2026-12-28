@echo off
cd /d "%USERPROFILE%\Downloads\UV5R-Mini-Flasher\Open-UV5R-Mini-main"
if exist "%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe" (
  start "" "%LOCALAPPDATA%\Programs\Python\Python312\pythonw.exe" tools\airwx_gui.py
) else (
  start "" pyw tools\airwx_gui.py
)
