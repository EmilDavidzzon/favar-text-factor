"""The unit descriptions used by the report, the dashboard and the ledger docs match the preregistered targets."""
from pathlib import Path

import yaml

from src.eval.run_forecasts import KIND
from src.report import target_units as U

REPO = Path(__file__).resolve().parents[1]


def test_every_target_has_a_unit_and_matches_the_preregistration():
    prereg = yaml.safe_load((REPO / "config" / "preregistration.yaml").read_text())
    assert U.SERIES == prereg["targets"]
    assert set(U.TARGETS) == set(KIND) == set(U.TABLE_LABEL.values())
    for k, kind in KIND.items():
        unit = U.TARGETS[k]["unit"]
        assert unit == ("per cent" if kind == "growth" else "percentage points")
        assert unit in U.TARGETS[k]["long"]
    assert "annualised" in U.TARGETS["ip"]["long"] and "change" in U.TARGETS["unemployment"]["long"]


def test_site_units_cover_the_table_labels():
    site = U.for_site()["targets"]
    assert set(site) == {"IP", "inflation", "unemployment"}
