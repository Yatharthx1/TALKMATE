"""
Root shortcut to run TALKMATE hardware and setup diagnostics.
Usage:
    python setup_check.py
"""
import sys
from talkmate.scripts.setup_check import run_checks

if __name__ == "__main__":
    success = run_checks()
    sys.exit(0 if success else 1)
