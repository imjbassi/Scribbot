"""Make the repo root and design/vision importable when pytest runs."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VISION = ROOT / "design" / "vision"
for path in (ROOT, VISION):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
