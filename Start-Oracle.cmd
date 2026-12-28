@echo off
setlocal
cd /d "%~dp0"
where py.exe >nul 2>nul
if errorlevel 1 goto fallback
py -3 oracle.py
goto finished
:fallback
where python.exe >nul 2>nul
if errorlevel 1 goto missing
python.exe oracle.py
goto finished
:missing
echo Oracle needs Python 3.12 or later. Nothing was installed.
pause
exit /b 1
:finished
if errorlevel 1 pause
