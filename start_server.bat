@echo off
title SecureDoc - Digital Document Verification Portal
echo ======================================================================
echo   Starting SecureDoc - Digital Document Verification Platform
echo ======================================================================
echo.

cd /d "%~dp0"
set PYTHONPATH=%~dp0backend

echo Starting Python Flask Server on http://127.0.0.1:5000 ...
start "" http://127.0.0.1:5000/
python backend\run.py

pause
