@echo off
REM Sensitivity GUI (Tkinter + matplotlib). First use: pip install -r src\gui\requirements.txt
cd /d "%~dp0"
python src\gui\app.py %*
if errorlevel 1 pause
