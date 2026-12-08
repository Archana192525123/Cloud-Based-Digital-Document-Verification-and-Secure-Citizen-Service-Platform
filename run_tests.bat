@echo off
title SecureDoc - Automated Unit & Integration Tests
echo ======================================================================
echo   Running SecureDoc Test Suite
echo ======================================================================
echo.

cd /d "%~dp0"
set PYTHONPATH=%~dp0backend

python -m unittest discover -s backend\tests -v

echo.
echo ======================================================================
echo   Test Execution Complete
echo ======================================================================
pause
