"""Test script to check package structure"""

import sys

sys.path.insert(0, ".")

try:
    # Try to import directly from module
    import radio_astronomy_calculator

    print(f"Module imported: {radio_astronomy_calculator}")

    # Try to access classes
    print(f"Classes available: {dir(radio_astronomy_calculator)}")

except Exception as e:
    print(f"Error: {e}")
    import traceback

    traceback.print_exc()
