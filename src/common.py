from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "pulse"
PROC = ROOT / "data" / "processed"
DB = ROOT / "data" / "upi.duckdb"
FIG = ROOT / "reports" / "figures"
# The exact data release this project was built on, so anyone can reproduce the numbers.
PULSE_COMMIT = "1239e9fa2c930c9a985c8bc9ab7d68da23e0b71c"


def connect(read_only=False):
    return duckdb.connect(str(DB), read_only=read_only)
