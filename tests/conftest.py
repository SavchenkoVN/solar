import sys
from pathlib import Path

_SRC_PACKAGE_DIR = Path(__file__).resolve().parent.parent / "src" / "solar_astronomy_calculator"
if str(_SRC_PACKAGE_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_PACKAGE_DIR))
