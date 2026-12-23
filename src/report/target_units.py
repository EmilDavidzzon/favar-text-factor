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


# what every table with Swedish forecasts has to say (the US ones use each month's own FRED-MD vintage)
VINTAGE_NOTE = "The Swedish forecasts use final-vintage data at every origin, not the data published at the time."
OUTCOME_NOTE = ("Their inflation outcome is not a published number: CPIF is seasonally adjusted for this project, over the full sample, "
                "so the outcome of a month also depends on later months.")


def caption_note() -> str:
    """One sentence for table captions: what each target is and its unit."""
    return ("Targets: IP is " + TARGETS["ip"]["long"] + "; inflation is " + TARGETS["inflation"]["long"]
            + "; unemployment is the " + TARGETS["unemployment"]["long"] + ".")


def for_site() -> dict:
    return {"targets": {lab: {"short": TARGETS[k]["short"], "unit": TARGETS[k]["unit"], "long": TARGETS[k]["long"]}
                        for lab, k in TABLE_LABEL.items()},
            "series": SERIES, "sweden": VINTAGE_NOTE + " " + OUTCOME_NOTE}
