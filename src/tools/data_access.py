import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = ROOT / "data"

def load_data(filename: str):
    with (DATA_DIR / filename).open(encoding="utf-8") as f:
        return json.load(f)
