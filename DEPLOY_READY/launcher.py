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
    proc_b = None # Initialize to None
    if os.path.exists(MT5_PATH_B):
        cmd_b = [sys.executable, "live_trader.py", "--account", "profile_b", "--path", MT5_PATH_B]
        cmd_b.extend(["--login", str(LOGIN_B), "--password", PASS_B, "--server", SERVER_B])
        proc_b = subprocess.Popen(cmd_b, creationflags=subprocess.CREATE_NEW_CONSOLE)
        print(f"✅ Profile B Started (PID: {proc_b.pid})")
    else:
        print(f"⚠️ Path B ({MT5_PATH_B}) not found. SKIPPING Profile B.")
    
    print("\n" + "="*60)
    print("ALL REQUESTED BOTS ARE RUNNING.")
    print("Check the new console windows for live logs.")
    print("Press Ctrl+C in THIS window to stop active bots.")
    print("="*60)
    
    # -------------------------------------------------------------------------
    # MONITORING LOOP
    # -------------------------------------------------------------------------
    try:
        while True:
            time.sleep(1)
            # Check if processes are still alive
            if proc_a.poll() is not None:
                print("❌ Profile A stopped unexpectedly!")
                break
            if proc_b and proc_b.poll() is not None:
                print("❌ Profile B stopped unexpectedly!")
                break
    except KeyboardInterrupt:
        print("\nStopping bots...")
        if proc_a: proc_a.terminate()
        if proc_b: proc_b.terminate()
        print("Shutdown complete.")

if __name__ == "__main__":
    try:
        run_launcher()
    except Exception as e:
        print("\n" + "!"*60)
        print("LAUNCHER CRASHED")
        print("!"*60)
        print(f"Error Details: {e}")
        import traceback
        traceback.print_exc()
        input("Press Enter to close...")
    except KeyboardInterrupt:
        print("\nLauncher stopped.")
        input("Press Enter to exit...")
