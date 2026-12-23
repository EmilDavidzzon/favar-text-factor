"""The live ledger may only grow (audit finding A10).

    python -m src.eval.check_ledger [COMMIT]

Compares live/ with COMMIT, by default HEAD, which in the daily job is main before the run. Every ledger file
of that commit must still be there and begin with the same bytes, new rows must have a later origin than the
country's rows before them, and each row needs its own hash. forecasts.sha256 lies next to the ledger and can be
rewritten with it, so the proof that no row was changed is the git history of main and not that file.
"""

from __future__ import annotations

import csv
import subprocess
import sys
from pathlib import Path

from src.eval.live import FIELDS, row_hash

REPO = Path(__file__).resolve().parents[2]
CSV, HASHES = "live/forecasts.csv", "live/forecasts.sha256"
FILES = [CSV, HASHES, "live/scores.csv", "live/first_releases.csv"]


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=repo, capture_output=True)


def read_rows(content: bytes | None) -> list[dict]:
    return list(csv.DictReader((content or b"").decode().splitlines()))


def problems(commit: str = "HEAD", repo: Path | None = None) -> list[str]:
    """What is wrong with the ledger in the working tree, compared with a commit. Empty when it only grew."""
    repo = repo or REPO
    if git(repo, "rev-parse", "-q", "--verify", commit + "^{commit}").returncode:
        raise RuntimeError(f"cannot read commit {commit}, so the ledger cannot be checked")
    then = {f: git(repo, "show", f"{commit}:{f}").stdout for f in FILES if git(repo, "ls-tree", commit, "--", f).stdout}
    now = {f: (repo / f).read_bytes() for f in FILES if (repo / f).exists()}
    found = []
    for f, old in then.items():
        if f not in now:
            found.append(f"{f} is gone")
        elif not now[f].startswith(old):
            found.append(f"{f} does not begin with its version in {commit}")

    rows, before = read_rows(now.get(CSV)), read_rows(then.get(CSV))
    if now.get(CSV, b"").startswith(then.get(CSV, b"")):
        for c in sorted({r["country"] for r in rows[len(before):]}):
            last = max((r["origin"] for r in before if r["country"] == c), default="")
            early = sorted({r["origin"] for r in rows[len(before):] if r["country"] == c and r["origin"] <= last})
            if early:
                found.append(f"new rows for {c} at origin {', '.join(early)}, which is not later than the last one, {last}")
    hashes = now.get(HASHES, b"").decode().split()
    if len(rows) != len(hashes):
        found.append(f"{len(rows)} rows and {len(hashes)} hashes")
    found += [f"row {i + 2} of {CSV} does not match its hash" for i, (r, h) in enumerate(zip(rows, hashes))
              if row_hash({k: r[k] for k in FIELDS}) != h]
    return found


def main(argv: list[str] | None = None) -> int:
    commit = ((sys.argv[1:] if argv is None else argv) or ["HEAD"])[0]
    found = problems(commit)
    for p in found:
        print(f"::error::live ledger: {p}")
    if not found:
        print(f"live ledger: only new rows since {commit}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
