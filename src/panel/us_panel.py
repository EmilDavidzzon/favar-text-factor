"""Build the US FRED-MD panel for a sample window: transform, screen, fill gaps, classify."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from src.models.factors import em_impute
from src.panel.transforms import remove_outliers, transform_panel


@dataclass
class UsPanel:
    X: pd.DataFrame  # complete transformed panel for the factors (EM-filled)
    transformed: pd.DataFrame  # all transformed series in the window, outliers set to NaN
    policy: pd.Series  # policy rate in levels
    tcodes: pd.Series
    slow: pd.Series  # bool per column of X
    groups: pd.Series  # FRED-MD group per column of X
    dropped: pd.DataFrame  # series left out of X and why
    outliers: pd.DataFrame  # (date, series, value) removed by the outlier rule
    n_filled: int  # cells filled by EM (gaps plus outliers)
    em_iterations: int


def classify_speed(columns, groups: pd.Series, slow_groups, overrides: dict) -> pd.Series:
    speed = pd.Series([g in slow_groups for g in groups.reindex(columns)], index=columns)
    for name, value in (overrides or {}).items():
        if name in speed.index:
            speed[name] = value == "slow"
    return speed


def build_us_panel(data: pd.DataFrame, tcodes: pd.Series, appendix: pd.DataFrame, cfg: dict, window: str) -> UsPanel:
    """cfg is the parsed config/us_bbe.yaml; window is a key of cfg['samples']."""
    start, end = cfg["samples"][window]["start"], cfg["samples"][window]["end"]
    pcfg = cfg["panel"]
    policy_name = cfg["policy"]["series"]

    trans = transform_panel(data, tcodes).loc[start:end]
    policy = data[policy_name].loc[start:end].astype(float)
    if policy.isna().any():
        raise ValueError(f"Policy rate {policy_name} has gaps in {start}..{end}")

    candidates = [c for c in trans.columns if not (c == policy_name and not cfg["policy"]["in_panel"])]
    miss_share = trans[candidates].isna().mean()
    keep = miss_share[miss_share <= pcfg["max_missing_share"]].index.tolist()
    dropped = pd.DataFrame(
        {
            "missing_share": miss_share[miss_share > pcfg["max_missing_share"]],
            "first_obs": [trans[c].first_valid_index() for c in miss_share.index if c not in keep],
        }
    )
    dropped["reason"] = "too many missing months in window"

    cleaned_all, mask_all = remove_outliers(trans, pcfg["outlier_n_iqr"])
    cleaned = cleaned_all[keep]
    mask = mask_all[keep]
    out_rows = [(d, c, trans.at[d, c]) for c in keep for d in mask.index[mask[c].to_numpy()]]
    outliers = pd.DataFrame(out_rows, columns=["date", "series", "value"])

    em = em_impute(cleaned.to_numpy(), r=pcfg["em_factors"])
    X = pd.DataFrame(em.filled, index=cleaned.index, columns=keep)

    app = appendix.reindex(keep)
    unknown = app.index[app["group"].isna()].tolist()
    if unknown:
        raise ValueError(f"FRED-MD columns that its appendix does not list, so their group is unknown (renamed at the source?): {', '.join(unknown)}")
    groups = app["group"].astype(int)
    slow = classify_speed(keep, groups, cfg["speed"]["slow_groups"], cfg["speed"].get("overrides"))

    return UsPanel(
        X=X,
        transformed=cleaned_all,
        policy=policy,
        tcodes=tcodes,
        slow=slow,
        groups=groups,
        dropped=dropped,
        outliers=outliers,
        n_filled=int(np.isnan(cleaned.to_numpy()).sum()),
        em_iterations=em.n_iter,
    )
