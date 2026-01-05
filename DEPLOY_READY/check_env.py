import sys
import os

print("="*60)
print("PYTHON ENVIRONMENT DIAGNOSTIC")
print("="*60)
print(f"Python Executable: {sys.executable}")
print(f"Python Version: {sys.version}")
print(f"Architecture: {'64-bit' if sys.maxsize > 2**32 else '32-bit'}")
print("-" * 60)

print("Attempting to import MetaTrader5...")
try:
    import MetaTrader5 as mt5
    print(f"✅ SUCCESS: MetaTrader5 version {mt5.__version__}")
    print(f"   Location: {mt5.__file__}")
except ImportError as e:
    print("❌ FAILED: MetaTrader5 not found.")
    print(f"   Error: {e}")
    print("\nAttempting to find it in sys.path:")
    for p in sys.path:
        print(f"   - {p}")

print("-" * 60)
print("Please run 'install_requirements.bat' again if it failed.")
print("="*60)
input("Press Enter to exit...")
