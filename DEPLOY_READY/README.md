# QT Funded Dual Deployment Guide 🚀

## 1. Prepare the Machine
1.  **Install Python 3.10+**: Download from [python.org](https://www.python.org/downloads/).
    *   **IMPORTANT**: Check the box **"Add Python to PATH"** during installation.

## 2. Install MetaTrader 5 (Twice)
We included a smart downloader for you.
1.  **Run `download_mt5.bat`**: This will download `mt5setup.exe`.
2.  **Install MT5 #1**:
    *   Run `mt5setup.exe`.
    *   Click "Settings", change folder to `C:\Program Files\MetaTrader 5`.
3.  **Install MT5 #2**:
    *   Run `mt5setup.exe` AGAIN.
    *   Click "Settings", change folder to `C:\Program Files\MetaTrader 5 V2`.

## 3. RUN THE BOTS 🟢
We made a Master Utility to handle everything (Libraries, Checks, Launching).

1.  **Double-click `run_master.bat`**.

That's it. 
*   It will install libraries if missing.
*   It will check your installation.
*   It will launch the bots.
*   If anything is wrong, it will tell you exactly what to fix.

**Monitoring:**
*   You will see two console windows (one for each bot).
*   Press `Ctrl+C` in the Launcher window to stop them.

Good luck. 🏆
