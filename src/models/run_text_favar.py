"""FAVAR plus speech factors, Sweden and the US.

    python -m src.models.run_text_favar

Text factor: the monthly mean dictionary hawkishness per institution (data/scores/monthly_factors.csv),
carried forward in months without speeches. It enters as an observed variable.
  Sweden: Riksbank factor in the domestic block, ECB factor in the foreign block.
  US:     Federal Reserve factor, closed-economy FAVAR on 1997-01 to 2026-09 with the 1-year Treasury
          yield (GS1) as indicator, because the funds rate was at zero for years, K = 3, 6 lags.
Orderings: main = each text factor just before its policy indicator; robustness = just after.
Each comparison also runs the same model without text on the same sample.
"""

from __future__ import annotations

import argparse
import copy
import json
import warnings
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import yaml  # noqa: E402

from src.fetch import fred_md  # noqa: E402
from src.models import run_sweden_favar as sw  # noqa: E402
from src.models.open_favar import open_favar_irf, standardize_cols  # noqa: E402
from src.models.plots_us_bbe import AQUA, BAND, BLUE, INK, INK2, ORANGE  # noqa: E402
from src.models.run_us_bbe import apply_transform_variant  # noqa: E402
from src.panel.us_panel import build_us_panel  # noqa: E402
from src.report import estimated  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
RESULTS = REPO / "reports" / "results"
FIGURES = REPO / "reports" / "figures"
TEXT = REPO / "data" / "scores" / "monthly_factors.csv"
CFG = REPO / "config" / "text_favar.yaml"


def text_factor(inst: str, idx: pd.DatetimeIndex, measure: str) -> pd.Series:
    m = pd.read_csv(TEXT, parse_dates=["month"])
    s = m[m.institution == inst].set_index("month")[measure].reindex(idx)
    if s.isna().any():
        raise ValueError(f"{inst} {measure} missing in {idx[0]:%Y-%m}..{idx[-1]:%Y-%m}")
    return s


def summarise(name, out, codes, ind_name, bands, extra_states: dict) -> pd.DataFrame:
    pt = sw.to_levels(out.point, codes)
    dr = sw.to_levels(out.draws, codes)
    rows = []
    series = list(out.names) + [ind_name] + list(extra_states)
    for j, c in enumerate(series):
        if j < len(codes):
            p_, d_ = pt[:, j], dr[:, :, j]
        else:
            col = out.info["shock_index"] if c == ind_name else extra_states[c]
            p_, d_ = out.state_point[:, col], out.state_draws[:, :, col]
        q = np.quantile(d_, bands, axis=0)
        for h in range(len(p_)):
            rows.append({"spec": name, "series": c, "h": h, "point": p_[h],
                         **{f"q{int(round(100 * a)):02d}": q[i, h] for i, a in enumerate(bands)}})
    return pd.DataFrame(rows)


def sweden_runs(cfg: dict, n_boot: int, spec: dict | None = None):
    """The Swedish FAVAR without speeches and with them in both orders. spec: another model than the main one (see run_first_round.py)."""
    inputs = sw.load_inputs()
    scfg, ecfg, fcfg, lv, ea = inputs
    frule = sw.foreign_rule(ea, ecfg, scfg["sample"]["start"], scfg["sample"]["end"])
    spec = dict(spec or sw.selected_main_spec(fcfg))   # main specification chosen by the stability rule (decisions log, 2026-12-19)
    spec.pop("instrument", None)
    d = sw.prepare(spec, scfg, ecfg, lv, ea, frule)
    idx = d["X"].index
    meas = cfg["measure"]
    t_rb = text_factor("riksbank", idx, meas).to_numpy()
    t_ecb = text_factor("ecb", idx, meas).to_numpy()
    R, Rf = d["Y"], d["Yf"]
    variants = {
        "se_no_text": dict(Yd=R, Yf=Rf, pos=-1, yd=[d["indicator"]], yf=[d["foreign"]]),
        "se_text_before": dict(Yd=np.column_stack([t_rb, R]), Yf=np.column_stack([t_ecb, Rf]), pos=-1,
                               yd=["TEXT_RIKSBANK", d["indicator"]], yf=["TEXT_ECB", d["foreign"]]),
        "se_text_after": dict(Yd=np.column_stack([R, t_rb]), Yf=np.column_stack([Rf, t_ecb]), pos=0,
                              yd=[d["indicator"], "TEXT_RIKSBANK"], yf=[d["foreign"], "TEXT_ECB"]),
    }
    codes = [d["tcode"][c] for c in d["targets"].columns]
    frames, meta, shocks = [], {}, {}
    for name, v in variants.items():
        out = open_favar_irf(d["Zd"], d["slow"], v["Yd"], d["Zf"], v["Yf"], d["targets"], K=spec["K"], Kf=spec["Kf"],
                             p=spec["p"], horizon=spec["horizon"], impact=spec["impact"], n_boot=n_boot, seed=spec["seed"],
                             policy_pos=v["pos"], yd_names=v["yd"], yf_names=v["yf"])
        extra = {nm: out.state_names.index(nm) for nm in ("TEXT_RIKSBANK", "TEXT_ECB") if nm in out.state_names}
        frames.append(summarise(name, out, codes, d["indicator"], spec["bands"], extra))
        shocks[name] = pd.Series(out.shock_series, index=idx[spec["p"]:])
        meta[name] = {"T": out.info["T"], "p": out.p, "state_names": out.state_names, "policy_shock_share": round(out.info["policy_shock_share"], 4),
                      "point_max_root": round(out.point_max_root, 4), "draws_max_root_above_1": float(np.mean(out.max_roots >= 1)),
                      "n_boot": n_boot, "sample": [str(idx[0].date()), str(idx[-1].date())]}
    return pd.concat(frames, ignore_index=True), meta, shocks


def us_runs(cfg: dict, n_boot: int, vintage: str | None = None):
    ucfg = yaml.safe_load((REPO / "config" / "us_bbe.yaml").read_text())
    ref = yaml.safe_load((REPO / "config" / "bbe_reference.yaml").read_text())
    data, tcodes = fred_md.load_current(vintage=vintage)
    appendix = fred_md.match_appendix(data.columns, fred_md.load_appendix())
    tc, _ = apply_transform_variant(tcodes, appendix, ucfg["transforms"]["bbe_appendix"], ref["series_map"])
    u = copy.deepcopy(ucfg)
    u["samples"]["text"] = {"start": cfg["us"]["start"], "end": cfg["us"]["end"]}
    u["policy"] = {"series": cfg["us"]["indicator"], "in_panel": False}
    P = build_us_panel(data, tc, appendix, u, "text")
    idx = P.X.index
    Zd = standardize_cols(P.X.to_numpy())
    slow = P.slow.reindex(P.X.columns).to_numpy()
    R = P.policy.to_numpy()
    t_fed = text_factor("fed", idx, cfg["measure"]).to_numpy()
    tg_ids = [t for t in cfg["us"]["targets"] if t in P.transformed.columns]
    targets = P.transformed.reindex(idx)[tg_ids]
    codes = [int(tc[c]) for c in tg_ids]
    variants = {
        "us_no_text": dict(Yd=R, pos=-1, yd=[cfg["us"]["indicator"]]),
        "us_text_before": dict(Yd=np.column_stack([t_fed, R]), pos=-1, yd=["TEXT_FED", cfg["us"]["indicator"]]),
        "us_text_after": dict(Yd=np.column_stack([R, t_fed]), pos=0, yd=[cfg["us"]["indicator"], "TEXT_FED"]),
    }
    frames, meta, shocks = [], {}, {}
    for name, v in variants.items():
        out = open_favar_irf(Zd, slow, v["Yd"], None, None, targets, K=cfg["us"]["K"], Kf=0, p=cfg["us"]["p"],
                             horizon=48, impact=0.25, n_boot=n_boot, seed=cfg["seed"], policy_pos=v["pos"], yd_names=v["yd"])
        extra = {"TEXT_FED": out.state_names.index("TEXT_FED")} if "TEXT_FED" in out.state_names else {}
        frames.append(summarise(name, out, codes, cfg["us"]["indicator"], cfg["bands"], extra))
        shocks[name] = pd.Series(out.shock_series, index=idx[cfg["us"]["p"]:])
        meta[name] = {"T": out.info["T"], "N": Zd.shape[1], "p": out.p, "state_names": out.state_names,
                      "policy_shock_share": round(out.info["policy_shock_share"], 4), "point_max_root": round(out.point_max_root, 4),
                      "draws_max_root_above_1": float(np.mean(out.max_roots >= 1)), "n_boot": n_boot, "sample": [str(idx[0].date()), str(idx[-1].date())]}
    return pd.concat(frames, ignore_index=True), meta, shocks


def shock_comparison(shocks: dict) -> pd.DataFrame:
    rows = []
    for country in ("se", "us"):
        base = shocks.get(f"{country}_no_text")
        if base is None:
            continue
        for k, s in shocks.items():
            if k.startswith(country) and k != f"{country}_no_text":
                j = pd.concat([base, s], axis=1).dropna()
                rows.append({"country": country, "model": k, "corr_with_no_text_shock": round(float(j.corr().iloc[0, 1]), 4),
                             "months": len(j)})
    return pd.DataFrame(rows)


LEGEND = {"no_text": "without speeches", "text_before": "speeches ordered before the indicator", "text_after": "speeches ordered after the indicator"}


def figure(irf: pd.DataFrame, specs: list[str], show: list[tuple[str, str]], path: Path, title: str) -> None:
    colors, dashes = [BLUE, ORANGE, AQUA], ["-", (0, (5, 2)), (0, (1.5, 1.5))]
    n = len(show)
    ncols = 4
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(12, 2.6 * nrows + 0.8), squeeze=False)
    for ax, (c, lab) in zip(axes.flat, show):
        for i, sname in enumerate(specs):
            x = irf[(irf.spec == sname) & (irf.series == c)].set_index("h")
            if x.empty:
                continue
            if i == 0:
                ax.fill_between(x.index, x.q05, x.q95, color=BAND, alpha=0.7, linewidth=0)
            ax.plot(x.index, x.point, color=colors[i], lw=1.6 if i == 0 else 1.3, linestyle=dashes[i], label=LEGEND[sname.split("_", 1)[1]])
        ax.axhline(0, color=INK2, lw=0.7)
        ax.set_title(lab, loc="left")
        ax.set_xticks([0, 12, 24, 36, 48])
    for ax in list(axes.flat)[n:]:
        ax.set_visible(False)
    h, l = axes.flat[0].get_legend_handles_labels()
    fig.suptitle(title, x=0.01, y=0.995, ha="left", fontweight="bold", color=INK, fontsize=13)
    fig.legend(h, l, loc="upper left", bbox_to_anchor=(0.01, 0.955), ncol=len(l), fontsize=11)
    fig.text(0.01, 0.005, "Responses to a 25 bp shock to the policy indicator. Band: 90%, model without speeches. Months on the x-axis.",
             fontsize=10, color=INK2)
    fig.tight_layout(rect=(0, 0.02, 1, 0.89))
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    fred_md.add_vintage_option(ap)
    vintage = ap.parse_args(argv).vintage
    warnings.simplefilter("ignore", RuntimeWarning)
    cfg = yaml.safe_load(CFG.read_text())
    n_boot = cfg["n_boot"]
    se_irf, se_meta, se_shocks = sweden_runs(cfg, n_boot)
    se_ind = next(iter(se_meta.values()))["state_names"][-1]
    us_irf, us_meta, us_shocks = us_runs(cfg, n_boot, vintage)
    irf = pd.concat([se_irf, us_irf], ignore_index=True)
    irf.round(6).to_csv(RESULTS / "text_favar_irf.csv", index=False)
    meta = {**se_meta, **us_meta}
    (RESULTS / "text_favar_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    estimated.note("speech_favar")
    comp = shock_comparison({**se_shocks, **us_shocks})
    comp.to_csv(RESULTS / "text_favar_shock_comparison.csv", index=False)
    print(comp.to_string(index=False))
    for k, v in meta.items():
        print(k, v["p"], v["policy_shock_share"], v["point_max_root"], v["sample"])
    ind_label = {"POLICY_RATE": "Policy rate", "GVB_2Y": "2-year yield"}.get(se_ind, se_ind)
    se_show = [(se_ind, f"{ind_label} (indicator), pp"), ("GDP_IND", "GDP indicator, %"), ("LFS_UNEMP_RATE", "Unemployment rate, pp"),
               ("CPIF", "CPIF, %"), ("KIX", "KIX (up = weaker krona), %"), ("HOUSE_PRICE", "House prices, %"),
               ("TEXT_RIKSBANK", "Riksbank speech hawkishness"), ("TEXT_ECB", "ECB speech hawkishness")]
    figure(irf, ["se_no_text", "se_text_before", "se_text_after"], se_show, FIGURES / "text_favar_sweden.png",
           "Sweden: FAVAR with and without speech factors")
    us_show = [(cfg["us"]["indicator"], "1-year Treasury (indicator), pp"), ("INDPRO", "Industrial production, %"),
               ("UNRATE", "Unemployment rate, pp"), ("CPIAUCSL", "CPI, %"), ("PAYEMS", "Payroll employment, %"),
               ("FEDFUNDS", "Federal funds rate, pp"), ("S&P 500", "S&P 500, %"), ("TEXT_FED", "Fed speech hawkishness")]
    figure(irf, ["us_no_text", "us_text_before", "us_text_after"], us_show, FIGURES / "text_favar_us.png",
           "US, 1997 to 2026: FAVAR with and without the Fed speech factor")


if __name__ == "__main__":
    main()
