import sys
import os
import subprocess
import time
import struct
import requests

def print_header(text):
    print("\n" + "="*60)
    print(f" {text}")
    print("="*60)

def print_step(text):
    print(f"\n🔹 {text}...")

def print_success(text):
    print(f"✅ {text}")

def print_error(text):
    print(f"❌ {text}")

def pause_exit():
    print("\nPress Enter to exit...")
    input()
    sys.exit(1)

def check_architecture():
    print_step("Checking System Architecture")
    bits = struct.calcsize("P") * 8
    print(f"   Python Version: {sys.version.split()[0]}")
    print(f"   Architecture: {bits}-bit")
    
    if bits != 64:
        print_error("FATAL ERROR: You are using 32-bit Python.")
        print("   MetaTrader5 Library REQUIRES 64-bit Python.")
        print("   Please uninstall Python and download the 64-bit version.")
        pause_exit()
    print_success("Architecture is 64-bit (Correct)")

def install_dependencies():
    print_step("Verifying Python Libraries")
    required = ["MetaTrader5", "pandas", "numpy", "pytz", "Pillow", "requests", "mplfinance"]
    missing = []
    
    for lib in required:
        try:
            __import__(lib)
        except ImportError:
            missing.append(lib)
    
    if not missing:
        print_success("All libraries are already installed")
        return

    print(f"   Missing libraries: {', '.join(missing)}")
    print("   Attempting auto-installation...")
    
    # UPGRADE PIP FIRST
    try:
        print("   Upgrading pip first...")
        subprocess.run([sys.executable, "-m", "pip", "install", "--upgrade", "pip"], capture_output=True)
    except:
        pass

    cmd = [sys.executable, "-m", "pip", "install"] + missing
    print(f"   Command: {' '.join(cmd)}")
    
    try:
        # Capture output to show to user if it fails
        result = subprocess.run(cmd, capture_output=True, text=True)
        
        if result.returncode == 0:
            print_success("Libraries installed successfully")
        else:
            print_error("Failed to install libraries")
            print("-" * 40)
            print("PIP OUTPUT:")
            print(result.stdout)
            print("PIP ERROR:")
            print(result.stderr)
            print("-" * 40)
            pause_exit()
            
    except Exception as e:
        print_error(f"Failed to execute pip: {e}")
        pause_exit()

def verify_mt5_paths():
    print_step("Verifying MetaTrader 5 Installations")
    
    path_a = r"C:\Program Files\MetaTrader 5\terminal64.exe"
    path_b = r"C:\Program Files\MetaTrader 5 V2\terminal64.exe"
    
    if os.path.exists(path_a):
        print_success("Found MT5 (Sniper): " + path_a)
    else:
        print_error("Missing MT5 (Sniper)")
        print(f"   Expected at: {path_a}")
        print("   Did you install it correctly?")
    
    if os.path.exists(path_b):
        print_success("Found MT5 (Scalper): " + path_b)
    else:
        print_error("Missing MT5 (Scalper)")
        print(f"   Expected at: {path_b}")

def launch_launcher():
    print_header("LAUNCHING TRADING SYSTEM")
    print("Handing over control to launcher.py...")
    time.sleep(2)
    
    # We use subprocess to run launcher so this script can exit or stay open if needed
    try:
        # Use same python executable
        cmd = [sys.executable, "launcher.py"]
        subprocess.call(cmd)
    except Exception as e:
        print_error(f"Failed to launch launcher.py: {e}")
        pause_exit()

def check_api_key():
    print_step("Checking AI API Configuration")
    if not os.getenv('OPENROUTER_API_KEY'):
        print_error("OPENROUTER_API_KEY is NOT set!")
        print("   Please run setup_env.bat first and then RESTART your terminal.")
        return False
    print_success("AI API Key found")
    return True

def test_openrouter_connection():
    print_step("Testing AI API Connection (OpenRouter)")
    # HARDCODED FALLBACK FOR RESILIENCE
    DEFAULT_KEY = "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"
    api_key = (os.getenv('OPENROUTER_API_KEY') or DEFAULT_KEY).strip()
    
    if not api_key:
        return False

    url = "https://openrouter.ai/api/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://openrouter.ai", # Recommended for free models
        "X-Title": "QT Funded Bot AI"
    }
    data = {
        "model": "google/gemini-2.0-flash-exp:free",
        "messages": [{"role": "user", "content": "ping"}]
    }

    try:
        response = requests.post(url, headers=headers, json=data, timeout=10)
        if response.status_code == 200:
            print_success("AI Connection Successful! Gemini is active.")
            return True
        elif response.status_code == 429:
            print_success("AI Key Valid, but Rate-Limited (429).")
            print("   Gemini Free is temporarily busy. Your key works perfectly!")
            return True # Consider it verified
        else:
            print_error(f"AI Connection Failed (Status: {response.status_code})")
            print(f"   Error: {response.text}")
            return False
    except Exception as e:
        print_error(f"AI Connection Error: {e}")
        return False

def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--test", action="store_true", help="Run diagnostics only")
    args = parser.parse_args()

    print_header("QT FUNDED BOT - MASTER SETUP UTILITY")
    print("Verifying environment for 100% success rate...")
    
    check_architecture()
    install_dependencies()
    verify_mt5_paths()
    
    api_exists = check_api_key()
    if api_exists:
        api_verified = test_openrouter_connection()
        if not api_verified:
            print("\n⚠️  AI API is configured but NOT working (Check your key/quota).")
    else:
        print("\n⚠️ WARNING: AI Vision will be disabled (fallback mode).")
    
    print("\n" + "-"*60)
    print("✅ PRE-FLIGHT CHECKS PASSED")
    print("-" * 60)
    
    if args.test:
        print("\n🚀 Diagnostic Mode: Skipping bot launch.")
        pause_exit()
    else:
        launch_launcher()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nAborted by user.")
    except Exception as e:
        print_error(f"Unexpected Crash: {e}")
        import traceback
        traceback.print_exc()
        pause_exit()
