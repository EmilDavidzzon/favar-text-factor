"""The live forecast ledger is append-only: every row written must still be there, unchanged."""
import csv
from pathlib import Path

from src.eval.live import FCST, FIELDS, HASH, row_hash


def test_ledger_rows_unchanged():
    if not FCST.exists():
        return
    with FCST.open() as f:
        rows = list(csv.DictReader(f))
    hashes = HASH.read_text().split() if HASH.exists() else []
    assert len(rows) >= len(hashes), "ledger rows were removed"
    for i, h in enumerate(hashes):
        assert row_hash({k: rows[i][k] for k in FIELDS}) == h, f"ledger row {i + 2} changed"


def test_row_hash_detects_change(tmp_path):
    r = {k: "x" for k in FIELDS}
    h = row_hash(r)
    r["forecast"] = "y"
    assert row_hash(r) != h
