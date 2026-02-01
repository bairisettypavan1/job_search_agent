@echo off
REM Navigate to the script's directory
cd /d "%~dp0"

REM Run the searcher using the specific Python 3.12 path found earlier
echo Starting Job Search Agent...
"%LOCALAPPDATA%\Programs\Python\Python312\python.exe" searcher.py

echo.
echo Job search finished.
pause
