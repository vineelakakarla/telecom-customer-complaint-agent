"""Shared JSON reader for synthetic project data."""
import json
from pathlib import Path
from typing import Any

# src/tools/data_access.py -> repository root -> data directory
DATA_DIR = Path(__file__).resolve().parents[2] / "data"


def load_data(filename: str) -> Any:
    """Load and parse a JSON dataset."""
    path = DATA_DIR / filename
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)
