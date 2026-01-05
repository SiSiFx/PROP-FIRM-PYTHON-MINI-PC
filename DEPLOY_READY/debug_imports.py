import sys
import os

print(f"Python: {sys.version}")
print(f"CWD: {os.getcwd()}")

try:
    print("Attempting to import prop_firm_manager...")
    import prop_firm_manager
    print("SUCCESS: prop_firm_manager imported")
except ImportError as e:
    print(f"FAILED: prop_firm_manager import error: {e}")
    import traceback
    traceback.print_exc()

try:
    print("\nAttempting to import vision_entry_judge...")
    import vision_entry_judge
    print("SUCCESS: vision_entry_judge imported")
except ImportError as e:
    print(f"FAILED: vision_entry_judge import error: {e}")
    import traceback
    traceback.print_exc()
