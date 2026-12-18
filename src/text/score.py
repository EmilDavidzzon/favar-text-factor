"""Speech scores: dictionary hawkishness, uncertainty share and FinBERT tone.

Each speech gets
  hawk       (H - D) / (H + D) in [-1, 1], from config/text_dictionary.yaml (0 and no_signal if H + D = 0)
  hawk_h, hawk_d  the counts
  uncert_raw share of tokens in the uncertainty list
  tone       mean over scored sentences of P(positive) - P(negative) from FinBERT (score_finbert)
Scores, never text, are written to data/scores/ (committed).
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

REPO = Path(__file__).resolve().parents[2]
DICT = REPO / "config" / "text_dictionary.yaml"
SCORES = REPO / "data" / "scores"

_TOKEN = re.compile(r"[a-z][a-z\-']*")
_SENT = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(])|\n{2,}")


@lru_cache(maxsize=1)
def dictionary() -> dict:
    d = yaml.safe_load(DICT.read_text())
    d["up"] = set(d["up"])
    d["down"] = set(d["down"])
    d["uncertainty"] = set(d["uncertainty"])
    d["hawk_concepts"] = [c.split() for c in d["concepts_hawkish"]]
    d["dove_concepts"] = [c.split() for c in d["concepts_dovish"]]
    return d


def sentences(text: str) -> list[str]:
    return [s.strip() for s in _SENT.split(text.replace("\r", "")) if len(s.strip()) > 20]


def tokens(s: str) -> list[str]:
    return _TOKEN.findall(s.lower())


def _concept_positions(toks: list[str], concepts: list[list[str]]) -> list[int]:
    """Start positions of concept matches; longer matches win, so "wage growth" is not also "growth"."""
    spans = []
    for c in sorted(concepts, key=len, reverse=True):
        n = len(c)
        for i in range(len(toks) - n + 1):
            if toks[i:i + n] == c and not any(a <= i < b or a < i + n <= b for a, b in spans):
                spans.append((i, i + n))
    return sorted(a for a, _ in spans)


def hawk_counts(text: str) -> tuple[int, int]:
    d = dictionary()
    w = d["window"]
    H = D = 0
    for s in sentences(text):
        t = tokens(s)
        if not t:
            continue
        ups = [i for i, x in enumerate(t) if x in d["up"]]
        downs = [i for i, x in enumerate(t) if x in d["down"]]
        for concepts, sign in ((d["hawk_concepts"], 1), (d["dove_concepts"], -1)):
            for p in _concept_positions(t, concepts):
                u = any(abs(i - p) <= w for i in ups)
                dn = any(abs(i - p) <= w for i in downs)
                if u and not dn:
                    H, D = (H + 1, D) if sign > 0 else (H, D + 1)
                elif dn and not u:
                    H, D = (H, D + 1) if sign > 0 else (H + 1, D)
        low = " ".join(t)
        H += sum(low.count(ph) for ph in d["policy_hawkish"])
        D += sum(low.count(ph) for ph in d["policy_dovish"])
    return H, D


def dictionary_scores(text: str) -> dict:
    H, D = hawk_counts(text)
    t = tokens(text)
    unc = sum(x in dictionary()["uncertainty"] for x in t) / max(len(t), 1)
    return {"hawk": (H - D) / (H + D) if H + D else 0.0, "hawk_h": H, "hawk_d": D, "no_signal": H + D == 0,
            "uncert_raw": unc, "n_tokens": len(t)}


def finbert_sentences(text: str, k: int) -> list[str]:
    """First k sentences that mention a hawkish or dovish concept (or the first k if none do)."""
    d = dictionary()
    concepts = d["hawk_concepts"] + d["dove_concepts"]
    out = []
    for s in sentences(text):
        t = tokens(s)
        if _concept_positions(t, concepts):
            out.append(s[:600])
        if len(out) >= k:
            break
    return out or [s[:600] for s in sentences(text)[:k]]


class FinBert:
    def __init__(self):
        import torch
        from transformers import BertForSequenceClassification, BertTokenizer
        cfg = dictionary()["finbert"]
        self.torch = torch
        torch.set_num_threads(int(os.environ.get("FINBERT_THREADS", "4")))
        self.tok = BertTokenizer.from_pretrained(cfg["model"], revision=cfg.get("revision"))
        self.model = BertForSequenceClassification.from_pretrained(cfg["model"], num_labels=3, revision=cfg.get("revision")).eval()
        labels = {i: l.lower() for i, l in self.model.config.id2label.items()}
        if not any(l.startswith("pos") for l in labels.values()):
            # Label order given on the model card: LABEL_0 neutral, LABEL_1 positive, LABEL_2 negative.
            labels = {0: "neutral", 1: "positive", 2: "negative"}
        self.labels = labels
        self.max_tokens = cfg["max_tokens"]

    def tone(self, sents: list[str], batch: int = 32) -> tuple[float, int]:
        if not sents:
            return float("nan"), 0
        vals = []
        with self.torch.no_grad():
            for i in range(0, len(sents), batch):
                enc = self.tok(sents[i:i + batch], padding=True, truncation=True, max_length=self.max_tokens, return_tensors="pt")
                p = self.torch.softmax(self.model(**enc).logits, dim=-1).numpy()
                pos = [j for j, l in self.labels.items() if l.startswith("pos")][0]
                neg = [j for j, l in self.labels.items() if l.startswith("neg")][0]
                vals.extend(p[:, pos] - p[:, neg])
        return float(np.mean(vals)), len(vals)
