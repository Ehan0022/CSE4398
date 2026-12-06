@echo off
REM Duyarlilik arayuzu (Tkinter + matplotlib). Ilk kullanimda: pip install -r src\arayuz\gereksinimler.txt
cd /d "%~dp0"
python src\arayuz\uygulama.py %*
if errorlevel 1 pause
