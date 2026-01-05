@echo off
echo ===================================================
echo QT FUNDED DUAL BOT - INSTALLER
echo ===================================================
echo.
echo Checking Python Architecture...
python -c "import struct; print('Python Arch: ' + str(struct.calcsize('P') * 8) + '-bit')"

echo Upgrading pip...
python -m pip install --upgrade pip

echo Installing Python Dependencies...
python -m pip install MetaTrader5 pandas numpy pytz Pillow requests mplfinance

if %errorlevel% neq 0 (
    echo.
    echo ❌ ERROR: Installation Failed!
    echo Possible Causes:
    echo 1. You installed 32-bit Python (MetaTrader5 requires 64-bit).
    echo 2. Your Python version is too old/new (Use Python 3.10, 3.11, or 3.12).
    echo 3. No Internet connection.
    echo.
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
