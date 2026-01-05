import MetaTrader5 as mt5
import sys
import os

def test_connection(path, login=None, password=None, server=None):
    print("-" * 60)
    print(f"Testing MT5 Path: {path}")
    print("-" * 60)
    
    # 1. Check Path Exists
    if not os.path.exists(path):
        print(f"❌ ERROR: File not found at {path}")
        return False

    # 2. Initialize
    print("Attempting to initialize MT5...")
    if not mt5.initialize(path=path):
        print(f"❌ ERROR: Failed to initialize MT5.")
        print(f"Last Error: {mt5.last_error()}")
        return False
    print("✅ MT5 Core Initialized.")

    # 3. Login (Optional)
    if login and password and server:
        print(f"Attempting to log in as {login} on {server}...")
        authorized = mt5.login(login=int(login), password=password, server=server)
        if authorized:
            print("✅ Login Successful.")
        else:
            print(f"❌ ERROR: Login Failed for user {login}.")
            print(f"Last Error: {mt5.last_error()}")
            mt5.shutdown()
            return False
    else:
        print("ℹ️ No credentials provided, using current session...")

    # 4. Get Info
    account_info = mt5.account_info()
    if account_info is None:
        print("❌ ERROR: Could not retrieve account info. Is MT5 connected to internet?")
        mt5.shutdown()
        return False
        
    print("\n📊 CONNECTION REPORT:")
    print(f"   Name:      {account_info.name}")
    print(f"   Login:     {account_info.login}")
    print(f"   Server:    {account_info.server}")
    print(f"   Balance:   {account_info.balance} {account_info.currency}")
    print(f"   Equity:    {account_info.equity}")
    print(f"   Leverage:  1:{account_info.leverage}")
    
    term_info = mt5.terminal_info()
    algo_status = "ENABLED ✅" if term_info.trade_allowed else "DISABLED ❌ (Please Enable Algo Trading Button!)"
    print(f"   Algo Trad: {algo_status}")

    print("-" * 60)
    print("RESULT: SYSTEM IS READY TO TRADE 🚀")
    print("-" * 60)
    
    mt5.shutdown()
    return True

if __name__ == "__main__":
    print("\n🔍 MT5 CONNECTION DIAGNOSTIC TOOL")
    print("Paste your path exactly as used in launcher.py\n")
    
    try:
        path = input("Enter MT5 Path (e.g. C:\\Program Files\\...\\terminal64.exe): ").strip().strip('"')
        
        use_login = input("Test Login? (y/n): ").lower()
        if use_login == 'y':
            login = input("Login ID: ")
            password = input("Password: ")
            server = input("Server: ")
            test_connection(path, login, password, server)
        else:
            test_connection(path)
            
        print("\nPress Enter to exit...")
        input()
    except KeyboardInterrupt:
        print("\nExiting...")
