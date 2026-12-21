#!/usr/bin/env python3
"""Run every test in this folder.

    python tests/run_all.py

Needs only numpy and matplotlib, the same as EchemPlotter itself.
"""
import os
import sys
import unittest

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover(here, pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
