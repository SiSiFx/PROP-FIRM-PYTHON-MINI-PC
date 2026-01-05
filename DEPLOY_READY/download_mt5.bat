@echo off
echo ===================================================
echo DOWNLOADING METATRADER 5 INSTALLER
echo ===================================================
echo.

echo Method 1: Trying CURL...
curl -L -f "https://download.mql5.com/cdn/web/metaquotes.software.corp/mt5/mt5setup.exe" -o mt5setup.exe

if %errorlevel% neq 0 (
    echo ⚠️ CURL Failed. Trying Method 2: PowerShell...
    powershell -Command "Invoke-WebRequest -Uri 'https://download.mql5.com/cdn/web/metaquotes.software.corp/mt5/mt5setup.exe' -OutFile 'mt5setup.exe'"
)

if not exist mt5setup.exe (
    echo.
    echo ❌ ALL DOWNLOAD METHODS FAILED!
    echo.
    echo Please download MANUALLY from this link:
    echo https://download.mql5.com/cdn/web/metaquotes.software.corp/mt5/mt5setup.exe
    echo.
    echo Place 'mt5setup.exe' in this folder and press Enter.
    pause
) else (
    echo.
    echo ✅ Download Complete: mt5setup.exe
)

echo.
echo ===================================================
echo INSTRUCTIONS FOR DUAL INSTALLATION
echo ===================================================
echo 1. Run mt5setup.exe -> Click Settings -> Install to "C:\Program Files\MetaTrader 5"
echo 2. Run mt5setup.exe AGAIN -> Click Settings -> Install to "C:\Program Files\MetaTrader 5 V2"
echo.
pause
