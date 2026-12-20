"""Which first-step reading reproduces BBE's QJE Figure II and Table I more closely?

BBE (2005, QJE) take the first K + M principal components in the first step (pp. 398, 404) and define
the factors that enter the VAR as those components less b_R * R_t (p. 405), which read literally keeps
K + M columns in the VAR. This script compares the three first steps of config/us_bbe.yaml:
  main     K principal components (the main spec)
  step_K1  K + M components, all K + M purged columns kept in the VAR
  step_KM  K + M components reduced to K (the variance rule of src/models/favar.py)

Table I: R2 of each plotted series on [1, factors, funds rate] against BBE's Table I (the values in
config/bbe_reference.yaml; QJE Table I prints the same values as Table 1 of the FEDS working paper).
Figure II: BBE's point estimates are traced from a local copy of the article (page 408), from a seed
point per panel read by eye, and compared with our point estimates in BBE's standard deviation units.
Only the 15 panels whose series and transformation match BBE's are traced.

The PDF and anything drawn from it stay local: output goes to reports/local/ (gitignored).
Needs poppler's pdftoppm. Uses the saved results; nothing is re-estimated.

Usage: python -m src.models.check_first_step --pdf /path/to/qje_120_1_387.pdf
"""

from __future__ import annotations

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from PIL import Image, ImageDraw, ImageFilter

REPO = Path(__file__).resolve().parents[2]
RESULTS = REPO / "reports" / "results"
OUT = REPO / "reports" / "local"
RUNS = {"main": "K", "step_K1": "K+M, all kept", "step_KM": "K+M reduced to K"}
DPI = 400

# QJE Figure II: 5 rows x 4 columns, BBE's panel order (as in config/bbe_reference.yaml), y limits from the
# tick labels; every frame spans months 0 to 48.
YLIMS = [[(-0.05, .15), (-1, 1.5), (-1, .5), (-0.05, .15)],
         [(-0.05, .15), (-.4, .4), (-.4, .4), (-.4, .4)],
         [(-.1, .1), (-.1, .1), (-.5, 1), (-.5, 1)],
         [(-.2, .8), (-.05, .15), (-.15, .05), (-.6, .2)],
         [(-.1, .1), (-.1, .1), (-.04, .06), (-.05, .05)]]
# Per comparable panel: blur (separates the solid line from the grey halftone band) and seeds (horizon,
# value) read by eye where the solid line is clear of the bands and the zero line.
TRACE = {"FEDFUNDS": (False, [(30, -0.015)]), "INDPRO": (False, [(24, -0.45)]), "CPIAUCSL": (False, [(36, -0.5)]),
         "TB3MS": (True, [(1, 0.1), (30, -0.015)]), "GS5": (False, [(40, -0.012)]),
         "BOGMBASE": (False, [(36, 0.03)]), "M2SL": (False, [(44, 0.07)]), "EXJPUSx": (False, [(12, 0.09)]),
         "CUMFNS": (True, [(1, 0.02), (12, -0.055)]), "DPCERA3M086SBEA": (True, [(12, -0.1), (44, 0.2)]),
         "UNRATE": (True, [(2, -0.022), (12, 0.045), (44, -0.006)]),
         "PAYEMS": (True, [(4, -0.06), (20, -0.022), (40, 0.008)]), "CES3000000008": (False, [(44, -0.24)]),
         "HOUST": (False, [(8, -0.06)]), "S&P div yield": (True, [(3, 0.025), (12, 0.008), (40, -0.015)])}
# Impact values read by eye where several lines start from one point (all our readings coincide there).
IMPACT = {"FEDFUNDS": 0.08, "GS5": 0.065, "PAYEMS": 0.0}


def render(pdf: Path, page: int) -> Image.Image:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", str(DPI), "-f", str(page), "-l", str(page), "-png", str(pdf),
                        str(Path(tmp) / "p")], check=True)
        return Image.open(next(Path(tmp).glob("p*.png"))).convert("L").copy()


def _runs(v: np.ndarray, minlen: int = 1) -> list[tuple[int, int]]:
    out, s = [], None
    for i, x in enumerate(np.append(v, False)):
        if x and s is None:
            s = i
        if not x and s is not None:
            if i - s >= minlen:
                out.append((s, i - 1))
            s = None
    return out


def _cluster(vals: list[int], gap: int = 15) -> list[int]:
    vals = sorted(vals)
    groups = [[vals[0]]]
    for v in vals[1:]:
        if v - groups[-1][-1] <= gap:
            groups[-1].append(v)
        else:
            groups.append([v])
    return [int(round(np.median(g))) for g in groups]


def frames(g: np.ndarray) -> tuple[list[int], list[int], list[int], list[int]]:
    """Panel frame edges (tops, bottoms, lefts, rights) from the long horizontal and vertical lines."""
    dark = g < 140
    long_ = int(0.1 * g.shape[1])
    rows = [y for y in range(g.shape[0]) if _runs(dark[y], long_)]
    cols = [x for x in range(g.shape[1]) if _runs(dark[:, x], long_)]
    ys, xs = _cluster(rows), _cluster(cols)
    if len(ys) != 10 or len(xs) != 8:
        raise ValueError(f"Expected 5 x 4 panel frames, found {len(ys) // 2} x {len(xs) // 2}")
    return ys[0::2], ys[1::2], xs[0::2], xs[1::2]


def trace(page: Image.Image, names: list[str]) -> dict[str, list[float]]:
    G = {False: np.asarray(page).astype(int), True: np.asarray(page.filter(ImageFilter.BoxBlur(2))).astype(int)}
    th = {False: 150, True: 85}
    tops, bots, lefts, rights = frames(G[False])
    res = {}
    for k, name in enumerate(names):
        if name not in TRACE:
            continue
        blur, seeds = TRACE[name]
        g, r_, c_ = G[blur], *divmod(k, 4)
        lo, hi = YLIMS[r_][c_]
        x0, x1, y0, y1 = lefts[c_] + 4, rights[c_] - 4, tops[r_] + 4, bots[r_] - 4

        def px_x(h):
            return lefts[c_] + (rights[c_] - lefts[c_]) * h / 48

        def px_y(v):
            return bots[r_] - (bots[r_] - tops[r_]) * (v - lo) / (hi - lo)

        def centres(x):
            return [(a + b) / 2 + y0 for a, b in _runs(g[y0:y1, x] < th[blur])]

        tracks = []
        for hs, vs in seeds:
            xs0 = int(round(px_x(hs)))
            start = min(centres(xs0), key=lambda z: abs(z - px_y(vs)))
            tr = {xs0: start}
            for step in (1, -1):
                hist, x = [(xs0, start)], xs0 + step
                while x0 <= x <= x1:
                    (xa, ya), (xb, yb) = hist[max(0, len(hist) - 6)], hist[-1]
                    pred = yb + ((yb - ya) / (xb - xa) * (x - xb) if len(hist) >= 6 else 0.0)
                    cand = centres(x)
                    best = min(cand, key=lambda z: abs(z - pred)) if cand else None
                    y = best if best is not None and abs(best - pred) <= 9 else pred
                    tr[x] = y
                    hist.append((x, y))
                    x += step
            tracks.append((xs0, tr))
        xs = np.arange(x0, x1 + 1)
        ys = np.array([min(tracks, key=lambda t: abs(t[0] - x))[1][x] for x in xs])
        vals = [lo + (bots[r_] - np.interp(min(max(px_x(h), x0), x1), xs, ys)) * (hi - lo) / (bots[r_] - tops[r_])
                for h in range(49)]
        if name in IMPACT:
            vals[0] = IMPACT[name]
        res[name] = [round(float(v), 4) for v in vals]
    return res


def overlay(page: Image.Image, names, traced, ours, path: Path) -> None:
    """Scan of the figure with the traced line (magenta) and our readings on top, for checking by eye."""
    tops, bots, lefts, rights = frames(np.asarray(page).astype(int))
    im = page.convert("RGB")
    d = ImageDraw.Draw(im)
    colours = {"trace": (255, 0, 255), "main": (0, 90, 220), "step_K1": (220, 30, 30), "step_KM": (240, 150, 0)}
    for k, name in enumerate(names):
        r_, c_ = divmod(k, 4)
        lo, hi = YLIMS[r_][c_]
        lines = ({"trace": traced[name]} if name in traced else {}) | {r: ours[r][name] for r in RUNS}
        for key, v in lines.items():
            v = np.clip(np.asarray(v), lo - 0.2 * (hi - lo), hi + 0.2 * (hi - lo))
            d.line([(lefts[c_] + (rights[c_] - lefts[c_]) * h / 48, bots[r_] - (bots[r_] - tops[r_]) * (y - lo) / (hi - lo))
                    for h, y in enumerate(v)], fill=colours[key], width=3)
    im.save(path)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", type=Path, required=True, help="local copy of BBE (2005), QJE 120(1), 387-422")
    ap.add_argument("--page", type=int, default=22, help="PDF page of Figure II (journal page 408)")
    a = ap.parse_args()
    ref = yaml.safe_load((REPO / "config" / "bbe_reference.yaml").read_text())
    meta = json.loads((RESULTS / "us_bbe_meta.json").read_text())
    irfs = pd.read_csv(RESULTS / "us_bbe_irfs.csv")
    names = list(ref["variables"])

    # Table I
    lines = ["## Table I: R2 on [1, factors, funds rate]", "",
             "| series | BBE | " + " | ".join(RUNS.values()) + " |", "|---|---|" + "---|" * len(RUNS)]
    comp = [n for n in names if ref["variables"][n]["same_transformation"] and n != "FEDFUNDS"]
    for n in names:
        lines.append(f"| {n} | {ref['variables'][n]['bbe_r2']:.3f} | "
                     + " | ".join(f"{meta['runs'][r]['r2'][n]:.3f}" for r in RUNS) + " |")
    summary = {}
    for r in RUNS:
        gap = np.array([abs(meta["runs"][r]["r2"][n] - ref["variables"][n]["bbe_r2"]) for n in comp])
        summary[r] = {"within_0.1": int((gap <= 0.1).sum()), "comparable": len(comp), "mean_gap": round(float(gap.mean()), 3)}
    lines += ["", "Comparable series (same series and transformation as BBE, funds rate excluded): "
              + "; ".join(f"{RUNS[r]}: {s['within_0.1']} of {s['comparable']} within 0.1, mean gap {s['mean_gap']}"
                          for r, s in summary.items()), ""]

    # Figure II
    ours = {}
    for r in RUNS:
        ours[r] = {}
        for n in names:
            key = f"{n}:growth" if ref["variables"][n].get("bbe_layout") == "growth" else n
            g = irfs[(irfs.run == r) & (irfs.series == key)].sort_values("horizon")
            ours[r][n] = (g["point"].to_numpy() * meta["sd_units"][n]).tolist()
    page = render(a.pdf, a.page)
    traced = trace(page, names)
    lines += ["## Figure II: RMS gap to BBE's traced point estimate, standard deviation units, months 0 to 48", "",
              "| series | " + " | ".join(RUNS.values()) + " | closest |", "|---|" + "---|" * (len(RUNS) + 1)]
    gaps = {r: {} for r in RUNS}
    for n, b in traced.items():
        for r in RUNS:
            gaps[r][n] = float(np.sqrt(np.mean((np.array(ours[r][n]) - np.array(b)) ** 2)))
        best = min(RUNS, key=lambda r: gaps[r][n])
        lines.append(f"| {n} | " + " | ".join(f"{gaps[r][n]:.4f}" for r in RUNS) + f" | {RUNS[best]} |")
    span = {n: YLIMS[k // 4][k % 4][1] - YLIMS[k // 4][k % 4][0] for k, n in enumerate(names)}
    lines += ["", f"- K closer than K+M, all kept, in {sum(gaps['main'][n] < gaps['step_K1'][n] for n in traced)} "
              f"of {len(traced)} panels; closer than K+M reduced to K in "
              f"{sum(gaps['main'][n] < gaps['step_KM'][n] for n in traced)}"]
    lines += [f"- {RUNS[r]}: mean RMS gap as a share of the panel's y range {np.mean([gaps[r][n] / span[n] for n in traced]):.3f}"
              for r in RUNS]
    for n in ("INDPRO", "CPIAUCSL"):
        b = np.array(traced[n])
        lines.append(f"- {n}: BBE min {b.min():.2f} at month {int(b.argmin())}, month 48 {b[48]:.2f}; "
                     + "; ".join(f"{RUNS[r]} min {min(ours[r][n]):.2f} at month {int(np.argmin(ours[r][n]))}, "
                                 f"month 48 {ours[r][n][48]:.2f}" for r in RUNS))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "first_step_check.md").write_text("\n".join(lines) + "\n")
    (OUT / "first_step_traced.json").write_text(json.dumps(traced))
    overlay(page, names, traced, ours, OUT / "first_step_overlay.png")
    print("\n".join(lines))
    print(f"\nwritten to {OUT}")


if __name__ == "__main__":
    main()
