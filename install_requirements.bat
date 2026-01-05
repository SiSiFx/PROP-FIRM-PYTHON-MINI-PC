@echo off
echo ===================================================
echo QT FUNDED DUAL BOT - INSTALLER
echo ===================================================
echo.
echo Installing Python Dependencies...
pip install MetaTrader5 pandas numpy pytz
echo.
if %errorlevel% neq 0 (
    echo ❌ Error installing packages! do you have python installed?
    pause
    exit /b
)

echo ✅ Dependencies Installed Successfully.
echo.
echo ===================================================
echo SETUP COMPLETE
echo ===================================================
echo.
echo To Start the Bots:
echo Run "python launcher.py"
echo.
pause
