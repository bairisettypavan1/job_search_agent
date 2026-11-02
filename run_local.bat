@echo off
REM Manual/local run (the daily run happens automatically on GitHub Actions).
REM Usage: run_local.bat            -> sends the email
REM        run_local.bat --dry-run  -> writes output\digest_<date>.html instead
cd /d "%~dp0"
"%~dp0env\Scripts\python.exe" -m agent.main %*
pause
