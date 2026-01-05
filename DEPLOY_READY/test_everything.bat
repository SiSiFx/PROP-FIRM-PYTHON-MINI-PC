@echo off
title QT SYSTEM - FULL DIAGNOSTIC
setlocal enabledelayedexpansion

echo ============================================================
echo          🔍 SYSTEM-WIDE DIAGNOSTIC & TEST 🔍
echo ============================================================
echo.

:: Check for Python
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python not found in PATH.
    echo Please install Python 3.10+ (64-bit) and check 'Add to PATH'.
    pause
    exit /b 1
)

:: Run Master Setup in Test Mode
echo [STEP 1] Running environment and AI checks...
python master_setup.py --test

if %errorlevel% neq 0 (
    echo.
    echo [FAILED] Diagnostics revealed issues. Please fix them before trading.
) else (
    echo.
    echo [SUCCESS] Everything is ready!
    echo You can now use run_master.bat to start the bot.
)

echo.
pause
