"""Put BBE's published impulse response figures next to ours, in the same layout and units.

The left half is a crop of the paper's own figure, so the output is written to
reports/local/ (gitignored) and the PDF is never committed. Needs poppler's
pdftoppm on the PATH.

Usage:
    python -m src.models.compare_bbe_figure --pdf /path/to/bbe_200403pap.pdf
"""

from __future__ import annotations

import argparse
import subprocess
import tempfile
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import yaml  # noqa: E402
from PIL import Image  # noqa: E402

from src.models.plots_us_bbe import INK, INK2, PAPER  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
REFERENCE = REPO / "config" / "bbe_reference.yaml"
FIGURES = REPO / "reports" / "figures"
OUT = REPO / "reports" / "local"
OURS = {"main": "us_bbe_main_bbe_layout.png", "K5": "us_bbe_K5_bbe_layout.png"}


def render_page(pdf: Path, page: int, dpi: int = 220) -> Image.Image:
    with tempfile.TemporaryDirectory() as tmp:
        stem = Path(tmp) / "page"
        subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-png", str(pdf), str(stem)],
                       check=True)
        png = next(Path(tmp).glob("page*.png"))
        return Image.open(png).convert("RGB").copy()


def crop_figure(page: Image.Image, top_share: float = 0.47, pad: int = 12) -> Image.Image:
    """Crop the plot block at the top of a figure page (the caption sits below it)."""
    a = np.asarray(page)
    region = a[: int(a.shape[0] * top_share)]
    ink = np.where((region < 235).any(axis=2))
    y0, y1 = ink[0].min(), ink[0].max()
    x0, x1 = ink[1].min(), ink[1].max()
    return page.crop((max(0, x0 - pad), max(0, y0 - pad), min(a.shape[1], x1 + pad), min(a.shape[0], y1 + pad)))


def side_by_side(paper: Image.Image, ours: Image.Image, left_title: str, right_title: str, path: Path) -> None:
    w = 22.0
    hl = paper.height / paper.width
    hr = ours.height / ours.width
    fig, (a, b) = plt.subplots(1, 2, figsize=(w, w / 2 * max(hl, hr) + 0.9),
                               gridspec_kw={"width_ratios": [1, 1]})
    for ax, img, title in ((a, paper, left_title), (b, ours, right_title)):
        ax.imshow(img)
        ax.set_axis_off()
        ax.set_title(title, loc="left", fontsize=11, color=INK, fontweight="bold")
    fig.text(0.01, 0.005, "Left: crop of the paper's figure (red and cyan lines are its 90% bands). Right: this repo. "
             "Both in standard deviation units, 25 bp funds rate shock, 48 months. For comparison only; "
             "not for publication.", fontsize=9, color=INK2, ha="left", va="bottom")
    fig.patch.set_facecolor(PAPER)
    fig.tight_layout(rect=(0, 0.03, 1, 1))
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pdf", required=True, type=Path)
    args = ap.parse_args(argv)
    ref = yaml.safe_load(REFERENCE.read_text())
    OUT.mkdir(parents=True, exist_ok=True)
    for run, fig in ref["figures"].items():
        paper = crop_figure(render_page(args.pdf, fig["page"]))
        ours = Image.open(FIGURES / OURS[run]).convert("RGB")
        path = OUT / f"side_by_side_{run}.png"
        side_by_side(paper, ours, f"BBE (FEDS 2004-03), {fig['label']}", "This repo, same layout and units", path)
        print(path.relative_to(REPO))


if __name__ == "__main__":
    main()
