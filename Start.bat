@echo off
setlocal
cd /d "%~dp0" || goto failed
if exist ".venv\Scripts\python.exe" goto install
where py.exe >nul 2>&1
if errorlevel 1 goto usepython
py -3 -m venv .venv
if errorlevel 1 goto failed
goto install
:usepython
python -m venv .venv
if errorlevel 1 goto failed
:install
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
".venv\Scripts\python.exe" app.py --open-browser
if errorlevel 1 goto failed
exit /b 0
:failed
echo RoleLens stopped. Check the error above and your Python installation.
pause
exit /b 1
