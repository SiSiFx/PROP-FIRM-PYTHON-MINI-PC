import subprocess
import sys
import time
import os

def run_launcher():
    print("="*60)
    print("🚀 QT INSTANT DUAL LAUNCHER")
    print("="*60)
    
    # -------------------------------------------------------------------------
    # CONFIGURATION - EDIT THESE PATHS & CREDENTIALS
    # -------------------------------------------------------------------------
    # Account A (Sniper) - QT 10k Instant
    # LOGIN: 10349790
    MT5_PATH_A = r"C:\Program Files\MetaTrader 5\terminal64.exe"
    LOGIN_A = 10349790
    PASS_A = "PssxDY%Ia2"
    SERVER_A = "QuantTekel-Server"
    
    # Account B (Scalper) - QT 10k Instant
    # LOGIN: 10349782
    MT5_PATH_B = r"C:\Program Files\MetaTrader 5 V2\terminal64.exe"
    LOGIN_B = 10349782
    PASS_B = "s58CJzyO4@"
    SERVER_B = "QuantTekel-Server"
    # -------------------------------------------------------------------------

    print("Starting Profile A (Sniper) and Profile B (Scalper)...")
    
    # Check if live_trader.py exists
    if not os.path.exists("live_trader.py"):
        print("❌ Error: live_trader.py not found!")
        return

    # Start Account A
    print(f"-> Launching Profile A (Path: {MT5_PATH_A})...")
    cmd_a = [sys.executable, "live_trader.py", "--account", "profile_a"]
    if os.path.exists(MT5_PATH_A):
        cmd_a.extend(["--path", MT5_PATH_A])
        cmd_a.extend(["--login", str(LOGIN_A), "--password", PASS_A, "--server", SERVER_A])
    else:
        print(f"⚠️ Warning: Path A not found: {MT5_PATH_A}. Using default.")
        
    proc_a = subprocess.Popen(cmd_a, creationflags=subprocess.CREATE_NEW_CONSOLE)
    print(f"✅ Profile A Started (PID: {proc_a.pid})")
    
    # Start Account B
    print(f"-> Launching Profile B (Path: {MT5_PATH_B})...")
    cmd_b = [sys.executable, "live_trader.py", "--account", "profile_b"]
    if os.path.exists(MT5_PATH_B):
        cmd_b.extend(["--path", MT5_PATH_B])
        cmd_b.extend(["--login", str(LOGIN_B), "--password", PASS_B, "--server", SERVER_B])
    else:
        print(f"⚠️ Warning: Path B not found: {MT5_PATH_B}. Using default.")

    proc_b = subprocess.Popen(cmd_b, creationflags=subprocess.CREATE_NEW_CONSOLE)
    print(f"✅ Profile B Started (PID: {proc_b.pid})")
    
    print("\n" + "="*60)
    print("BOTH BOTS ARE RUNNING.")
    print("Check the new console windows for live logs.")
    print("Press Ctrl+C in THIS window to stop both bots.")
    print("="*60)
    
    try:
        while True:
            time.sleep(1)
            if proc_a.poll() is not None:
                print("⚠️ Profile A exited unexpectedly!")
                break
            if proc_b.poll() is not None:
                print("⚠️ Profile B exited unexpectedly!")
                break
    except KeyboardInterrupt:
        print("\n🛑 Stopping bots...")
        proc_a.terminate()
        proc_b.terminate()
        print("Shutdown complete.")

if __name__ == "__main__":
    run_launcher()
