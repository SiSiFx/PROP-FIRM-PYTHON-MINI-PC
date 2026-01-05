@echo off
title QT FUNDED - AI TRADING MASTER
color 0A
cls
echo.
echo ============================================================
echo          🚀 QT FUNDED - AI AUTONOMOUS TRADER 🚀
echo ============================================================
echo.
echo   This script will verify your environment and launch the bot.
echo.
python master_setup.py
if %errorlevel% neq 0 (
    echo.
    echo ❌ MASTER SETUP FAILED. Please read the error above.
    pause
)
pause
