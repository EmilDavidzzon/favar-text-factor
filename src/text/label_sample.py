"""Second validation sample and labelling excerpts (decisions log, 2026-12-19, tests of the text factor).

    python -m src.text.label_sample OUTDIR

Draws 150 new English speeches, 50 per institution, spread over years in proportion to the number of
speeches with at least one per year where possible, from speeches not in the first sample (seed
20261219). Writes the sample to data/scores/validation_sample2.csv (identifiers and links only) and
the excerpts, which are speech text and are not committed, to OUTDIR in batches of 25.

Excerpt rule (the first run's description: paragraphs on monetary policy and inflation, at most about
1100 words): paragraphs that mention one of POLICY_TERMS, in document order, up to 1100 words; if they
give fewer than 300 words, the opening paragraphs are added in order until 1100 words.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src.text import bis

REPO = Path(__file__).resolve().parents[2]
SCORES = REPO / "data" / "scores"
SEED = 20261219
PER_INSTITUTION = 50
MAX_WORDS = 1100
MIN_POLICY_WORDS = 300
POLICY_TERMS = re.compile(
    r"\b(inflation|monetary policy|interest rates?|policy rates?|repo rate|key rates?|federal funds|price stability|"
    r"tighten\w*|eas(e|ing)|rate (cut|hike|increase|rise)s?|asset purchases?|forward guidance|wage growth|"
    r"economic outlook|unemployment|deflation)\b", re.I)


def allocate(counts: pd.Series, n: int) -> pd.Series:
    """Speeches per year: one per year where possible, the rest in proportion to counts (largest remainder)."""
    counts = counts[counts > 0].sort_index()
    take = pd.Series(0, index=counts.index)
    if len(counts) >= n:
        rng = np.random.default_rng(SEED)
        years = rng.choice(counts.index.to_numpy(), size=n, replace=False, p=(counts / counts.sum()).to_numpy())
        take.loc[years] = 1
        return take
    take[:] = 1
    rest = n - len(counts)
    cap = counts - take
    share = cap / cap.sum() * rest
    extra = np.floor(share).astype(int).clip(upper=cap)
    take += extra
    left = n - take.sum()
    order = (share - np.floor(share)).sort_values(ascending=False).index
    for y in order:
        if left == 0:
            break
        if take[y] < counts[y]:
            take[y] += 1
            left -= 1
    return take


def draw(corpus: pd.DataFrame, exclude: set[str]) -> pd.DataFrame:
    rng = np.random.default_rng(SEED)
    elig = corpus[corpus.english & ~corpus.speech_id.isin(exclude)].copy()
    elig["year"] = pd.to_datetime(elig.speech_date).dt.year
    out = []
    for inst in ("riksbank", "ecb", "fed"):
        e = elig[elig.institution == inst]
        take = allocate(e.groupby("year").size(), PER_INSTITUTION)
        for y, k in take.items():
            if k:
                g = e[e.year == y]
                out.append(g.iloc[np.sort(rng.choice(len(g), size=int(k), replace=False))])
    return pd.concat(out, ignore_index=True)


def excerpt(text: str) -> str:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    def take(ps):
        words, kept = 0, []
        for p in ps:
            w = p.split()
            if words + len(w) > MAX_WORDS:
                kept.append(" ".join(w[: MAX_WORDS - words]))
                words = MAX_WORDS
                break
            kept.append(p)
            words += len(w)
        return kept, words
    pol = [p for p in paras if POLICY_TERMS.search(p)]
    kept, words = take(pol)
    if words < MIN_POLICY_WORDS:
        kept, words = take(paras)
    return "\n\n".join(kept)


def write_batches(df: pd.DataFrame, texts: dict[str, str], outdir: Path, prefix: str, size: int = 25) -> None:
    outdir.mkdir(parents=True, exist_ok=True)
    for b in range(0, len(df), size):
        chunk = df.iloc[b:b + size]
        lines = []
        for _, r in chunk.iterrows():
            lines += [f"=== SPEECH {r.speech_id}", f"Institution: {r.institution}", f"Date: {str(r.speech_date)[:10]}",
                      f"Title: {r.title}", "", texts[r.speech_id], ""]
        (outdir / f"{prefix}_{b // size}.md").write_text("\n".join(lines))


def main(argv=None) -> None:
    argv = argv if argv is not None else sys.argv[1:]
    outdir = Path(argv[0])
    first = pd.read_csv(SCORES / "validation_sample.csv")
    corpus = bis.load_corpus()
    sample = draw(corpus, set(first.speech_id))
    sample[["speech_id", "url", "institution", "speech_date", "title"]].assign(
        speech_date=lambda d: pd.to_datetime(d.speech_date).dt.date).to_csv(SCORES / "validation_sample2.csv", index=False)
    texts = {r.speech_id: excerpt(r.text) for _, r in sample.iterrows()}
    order = sample.sample(frac=1, random_state=SEED)   # mix institutions and years across batches
    write_batches(order, texts, outdir, "new")
    print(sample.groupby("institution").size().to_dict(), "speeches;", len(texts), "excerpts in", outdir)


if __name__ == "__main__":
    main()
