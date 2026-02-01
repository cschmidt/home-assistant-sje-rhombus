#!/usr/bin/env python3
"""
Standalone test script for SJE Rhombus communication via BLE.

This can run directly without installing the package.
For the full package, install with: pip install -e .
"""

import sys
from pathlib import Path

# Add src to path for standalone execution
src_path = Path(__file__).parent / "src"
if src_path.exists():
    sys.path.insert(0, str(src_path))

from sje_rhombus.cli import main

if __name__ == "__main__":
    main()
