import MetaTrader5 as mt5
import time
import sys

# -----------------------------------------------------------------------------
# CONFIG (Using locally available MT5)
# -----------------------------------------------------------------------------
MT5_PATH = r"C:\Program Files\MetaTrader 5\terminal64.exe"

# Credentials from launcher.py
LOGIN_A = 10349790
PASS_A = "PssxDY%Ia2"
SERVER_A = "QuantTekel-Server"

LOGIN_B = 10349782
PASS_B = "s58CJzyO4@"
SERVER_B = "QuantTekel-Server"

def test_login(name, login, password, server):
    print(f"\n🔍 Testing {name} (Login: {login})...")
    
    if not mt5.initialize(path=MT5_PATH):
        print(f"❌ Failed to initialize MT5: {mt5.last_error()}")
        return False

    # Login
    authorized = mt5.login(login=login, password=password, server=server)
    
    if authorized:
        info = mt5.account_info()
        print(f"✅ SUCCESS: {name} Connected!")
        print(f"   Name: {info.name}")
        print(f"   Balance: {info.balance}")
        print(f"   Equity: {info.equity}")
        print(f"   Server: {info.server}")
        return True
    else:
        print(f"❌ FAILED to Login to {name}: {mt5.last_error()}")
        return False

def main():
    print("="*60)
    print("SEQUENTIAL ACCOUNT TESTER")
    print("Testing both logins on the single local MT5 terminal")
    print("="*60)
    
    # Test A
    if test_login("Account A (Sniper)", LOGIN_A, PASS_A, SERVER_A):
        print("   Logging out of A...")
    else:
        print("⚠️ Stopping test due to failure.")
        sys.exit(1)
        
    time.sleep(2)
    
    # Test B
    if test_login("Account B (Scalper)", LOGIN_B, PASS_B, SERVER_B):
        print("   Test Complete.")
    else:
        print("⚠️ Account B Failed.")
        sys.exit(1)

    print("\n" + "="*60)
    print("✅ BOTH ACCOUNTS ARE VALID AND WORKING")
    print("="*60)
    mt5.shutdown()
    input("Press Enter to exit...")

if __name__ == "__main__":
    main()
