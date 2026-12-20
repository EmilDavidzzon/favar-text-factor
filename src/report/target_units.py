"""Units and transformations of the forecast targets, for tables, captions, the dashboard and the ledger docs.

The definitions follow config/preregistration.yaml and src/eval/run_forecasts.py (KIND, monthly_x, truth):
a growth target is 1200 times the log change of the series over the h months ahead, divided by h, so the
average annualised growth rate in per cent; the unemployment target is the change in the unemployment rate
over the h months ahead, in percentage points. This module only describes them; it changes no number.
"""

from __future__ import annotations

SERIES = {
    "us": {"ip": "INDPRO", "inflation": "CPIAUCSL", "unemployment": "UNRATE"},
    "sweden": {"ip": "IP_BD", "inflation": "CPIF", "unemployment": "LFS_UNEMP_RATE"},
}

# label as it appears in the result tables -> key used in the ledger
TABLE_LABEL = {"IP": "ip", "inflation": "inflation", "unemployment": "unemployment"}

TARGETS = {
    "ip": {
        "short": "IP growth, % annualised",
        "unit": "per cent",
        "long": "industrial production, average annualised growth over the h months ahead, per cent "
                "(1200 times the log change, divided by h; at h = 1, annualised monthly growth)",
    },
    "inflation": {
        "short": "Inflation, % annualised",
        "unit": "per cent",
        "long": "CPI inflation (CPIF for Sweden), average annualised rate over the h months ahead, per cent "
                "(1200 times the log change, divided by h; at h = 1, annualised monthly inflation)",
    },
    "unemployment": {
        "short": "Unemployment, change in pp",
        "unit": "percentage points",
        "long": "change in the unemployment rate over the h months ahead, percentage points",
    },
}


def caption_note() -> str:
    """One sentence for table captions: what each target is and its unit."""
    return ("Targets: IP is " + TARGETS["ip"]["long"] + "; inflation is " + TARGETS["inflation"]["long"]
            + "; unemployment is the " + TARGETS["unemployment"]["long"] + ".")


def for_site() -> dict:
    return {"targets": {lab: {"short": TARGETS[k]["short"], "unit": TARGETS[k]["unit"], "long": TARGETS[k]["long"]}
                        for lab, k in TABLE_LABEL.items()},
            "series": SERIES}
