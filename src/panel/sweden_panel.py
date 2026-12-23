"""Build the Swedish panel: seasonal adjustment, transformations, window, gaps, outliers.

Input: monthly levels from src.fetch.sweden (data/processed/sweden_levels.csv).
Steps per series, in this order:
1. Seasonal adjustment with STL on the full history where the config says `sa: stl`, applied only
   if the stable-seasonality F-test rejects at `stl.seasonality_test_alpha`; otherwise the series
   is left as is. The same test is run after adjustment (SCB's or ours) to flag residual seasonality.
2. Transformation with the config's tcode (FRED-MD codes).
3. Restrict to the sample window.
Then for the panel: drop series with more than `max_missing_share` of the window
missing, set outliers (ten interquartile ranges from the median) to missing,
and fill gaps with the EM algorithm, as for the US panel.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.models.factors import em_impute
from src.panel.seasonal import stable_seasonality_test, stl_adjust
from src.panel.transforms import remove_outliers, transform_series


@dataclass
class SwedenPanel:
    X: pd.DataFrame  # complete transformed panel (EM-filled), kept series only
    transformed: pd.DataFrame  # every series, transformed, in the window, outliers set to NaN
    adjusted_levels: pd.DataFrame  # levels after seasonal adjustment, full history
    meta: pd.DataFrame  # one row per series: config fields plus coverage and diagnostics
    dropped: pd.DataFrame
    outliers: pd.DataFrame
    n_filled: int
    em_iterations: int


def build_sweden_panel(levels: pd.DataFrame, cfg: dict, lagged: list[str] | None = None) -> SwedenPanel:
    """The panel of one window. lagged: series that enter X one month late (the slow ones at a forecast origin, which
    are published a month later). They are lagged before the gaps are filled, so that no month of X is empty for them
    by construction; X then starts one month after the window does."""
    pcfg = cfg["panel"]
    start, end = cfg["sample"]["start"], cfg["sample"]["end"]
    specs = {s["id"]: s for s in cfg["series"]}
    excluded = set(cfg.get("policy", {}).get("exclude_from_panel", []) or [])

    adjusted, transformed, rows = {}, {}, []
    for sid, spec in specs.items():
        x = levels[sid].dropna()
        x.name = sid
        alpha = pcfg["stl"]["seasonality_test_alpha"]
        strength, sa_applied = np.nan, spec["sa"] == "source"
        f_raw, p_raw = (stable_seasonality_test(x) if spec["sa"] != "none" else (np.nan, np.nan))
        if spec["sa"] == "stl":
            x_adj, strength = stl_adjust(x, pcfg["stl"]["period"], pcfg["stl"]["robust"], log=True)
            if p_raw < alpha:
                x, sa_applied = x_adj, True
        f_after, p_after = (stable_seasonality_test(x) if spec["sa"] != "none" else (np.nan, np.nan))
        adjusted[sid] = x
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            transformed[sid] = transform_series(x, spec["tcode"])
        rows.append({"id": sid, "label": spec["label"], "group": spec["group"], "source": spec["source"],
                     "sa": spec["sa"], "tcode": spec["tcode"], "speed": spec["speed"], "reason": spec["reason"],
                     "first_obs": x.index.min(), "last_obs": x.index.max(),
                     "seasonal_F_before": round(f_raw, 2), "seasonal_p_before": p_raw,
                     "stl_applied": sa_applied if spec["sa"] == "stl" else None, "stl_seasonal_strength": strength,
                     "seasonal_F_after": round(f_after, 2), "seasonal_p_after": p_after,
                     "residual_seasonality_flag": bool(p_after < alpha) if spec["sa"] != "none" else None})

    adjusted_df = pd.DataFrame(adjusted).sort_index()
    trans = pd.DataFrame(transformed).sort_index()
    window = trans.reindex(pd.date_range(start, end, freq="MS"))
    meta = pd.DataFrame(rows).set_index("id")
    meta["missing_in_window"] = window.isna().sum()
    meta["missing_share"] = window.isna().mean().round(4)

    drop_rule = meta["missing_share"] > pcfg["max_missing_share"]
    dropped = meta.loc[drop_rule, ["label", "first_obs", "last_obs", "missing_share"]].copy()
    dropped["reason"] = "more than {:.0%} of the window missing".format(pcfg["max_missing_share"])
    for sid in excluded:
        dropped.loc[sid, ["label", "reason"]] = [specs[sid]["label"], "policy indicator, kept out of the factor panel"]
    keep = [c for c in window.columns if c not in dropped.index]
    meta["in_panel"] = meta.index.isin(keep)

    cleaned_all, mask_all = remove_outliers(window, pcfg["outlier_n_iqr"])
    out_rows = [(d, c, window.at[d, c]) for c in keep for d in mask_all.index[mask_all[c].to_numpy()]]
    outliers = pd.DataFrame(out_rows, columns=["date", "series", "value"])
    cleaned = cleaned_all[keep]
    if lagged:
        late = [c for c in keep if c in lagged]
        cleaned = cleaned.assign(**{c: cleaned[c].shift(1) for c in late}).iloc[1:]
    em = em_impute(cleaned.to_numpy(), r=pcfg["em_factors"])
    X = pd.DataFrame(em.filled, index=cleaned.index, columns=keep)
    return SwedenPanel(X=X, transformed=cleaned_all, adjusted_levels=adjusted_df, meta=meta, dropped=dropped,
                       outliers=outliers, n_filled=int(np.isnan(cleaned.to_numpy()).sum()), em_iterations=em.n_iter)
