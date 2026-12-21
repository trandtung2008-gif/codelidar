"""Load this checkout even when pytest runs from another environment with -I."""
import os
import sys
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

# Import the independent synthetic evidence cases without installing verification tools.
sys.path.insert(1, str(Path(__file__).resolve().parents[1]))
