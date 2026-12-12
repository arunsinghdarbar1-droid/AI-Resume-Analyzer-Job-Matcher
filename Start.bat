@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto end
start "" cmd /c "timeout /t 4 /nobreak >nul & start http://127.0.0.1:8765"
.venv\Scripts\python.exe app.py
:end
pause
