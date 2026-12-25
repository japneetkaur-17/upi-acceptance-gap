"""Rebuild everything from the raw data: python run_all.py"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / "src"))
import extract, build, analyse, dashboard, excel

for step in (extract, build, analyse, dashboard, excel):
    print(f"\n=== {step.__name__} ===")
    step.main()
print("\nDone. Open docs/index.html")
