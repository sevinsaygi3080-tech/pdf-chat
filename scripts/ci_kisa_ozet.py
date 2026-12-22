#!/usr/bin/env python3
"""ci_ozet.py kisa ozet betiginin takma adi."""
import sys
from pathlib import Path

_KOK = Path(__file__).resolve().parents[1]
if str(_KOK / "scripts") not in sys.path:
    sys.path.insert(0, str(_KOK / "scripts"))

from ci_ozet import *  # noqa: F401,F403
import ci_ozet as _mod

if __name__ == "__main__":
    sys.exit(_mod.main(sys.argv))