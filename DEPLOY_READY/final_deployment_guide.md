# 🚀 QT FUNDED DUAL BOT - DEPLOYMENT GUIDE

**Goal**: Run two accounts ($10k Instant) on one Windows Machine.

## 1. Prepare the Machine
1.  **Install Python 3.10+**: Download from [python.org](https://www.python.org/downloads/).
    *   **IMPORTANT**: Check the box **"Add Python to PATH"** during installation.

## 2. Install MetaTrader 5 (Twice)
You need two separate terminals.
1.  **Install MT5 #1**:
    *   Run installer.
    *   Click "Settings", change folder to `C:\Program Files\MetaTrader 5`.
    *   **Login**: `10349790` (Sniper).
2.  **Install MT5 #2**:
    *   Run installer AGAIN.
    *   Click "Settings", change folder to `C:\Program Files\MetaTrader 5 (2)`.
    *   **Login**: `10349782` (Scalper).

*Note: Ensure both terminals have "Algo Trading" enabled (Green Button).*

## 3. Setup the Bot
1.  Create a folder on your Desktop (e.g., `QT_Bot`).
2.  Copy these files into it:
    *   `live_trader.py`
    *   `launcher.py`
    *   `install_requirements.bat`
    *   (Optional) `verify_setup.py`

## 4. Run It
1.  Double-click `install_requirements.bat` (Run once to install libraries).
2.  Open a terminal (cmd) in that folder.
3.  Run:
    ```bash
    python launcher.py
    ```

**That's it.**
The launcher will start two windows, connect to your accounts, and begin trading.

---

## 🛑 Emergency Controls
*   **Stop Everything**: Press `Ctrl+C` in the launcher window.
*   **Panic Button**: Close the MT5 terminals manually.

## 📊 Dashboard
*   **Active**: `live_trader_profile_a.log` (Sniper Actions)
*   **Active**: `live_trader_profile_b.log` (Scalper Actions)
