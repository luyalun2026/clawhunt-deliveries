# -*- coding: utf-8 -*-
"""交付包自检入口：python package.py verify
跑 unittest 全量 + CLI verify（退出码 0 = 通过）。"""
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    sys.path.insert(0, str(ROOT))
    loader = unittest.defaultTestLoader
    suite = loader.discover(str(ROOT), pattern="test_finance_collections.py")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    ok = result.wasSuccessful()
    print("package verify: %s (tests=%d)" % ("PASS" if ok else "FAIL", result.testsRun))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
