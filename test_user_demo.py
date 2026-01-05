import MetaTrader5 as mt5
import sys

def test_specific_connection():
    path = r"C:\Program Files\MetaTrader 5\terminal64.exe"
    login = 1512190293
    password = r"6$$?xB5q!"
    
    servers_to_try = ["FTMO-Demo"] # User confirmed this
    
    print("-" * 60)
    print(f"Testing Connection for FTMO (Targeted)")
    print("-" * 60)

    # Bare init
    if not mt5.initialize(path=path):
        print(f"❌ Bare Init failed: {mt5.last_error()}")
        return
    else:
        print("✅ Bare Init Success!")

    for server in servers_to_try:
        print(f"\n--- Trying Server: {server} ---")
        if mt5.login(login=login, password=password, server=server):
            print(f"✅ SUCCESS! Connected to {server}")
            info = mt5.account_info()
            if info:
                print(f"   Name: {info.name}")
                print(f"   Balance: {info.balance} {info.currency}")
                print(f"   Equity: {info.equity}")
                mt5.shutdown()
                return
            else:
                 print("   Connected but failed to get account info?")
        else:
            print(f"❌ Failed to connect to {server}: {mt5.last_error()}")

    mt5.shutdown()

if __name__ == "__main__":
    test_specific_connection()
