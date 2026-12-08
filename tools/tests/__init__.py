"""Tests of the agentic tooling itself: `./ag selftest` (unittest, no extra dependency)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # `import helpers` from any test module
