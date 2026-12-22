"""Run a module of this project on the input files frozen on 22 December 2026.

    python tools/frozen.py --check
    python tools/frozen.py src.models.run_sweden_favar [arguments of the module]

The corrections of 22 December 2026 (docs/SPEC.md, decisions log of that day) were all computed from one
set of raw files. The files are not in the repository; data/frozen_2026-12-22.sha256 holds their hashes,
one line per file under data/raw/. This script

  1. compares every file with its hash and stops if one is missing, changed or not in the list,
  2. sets today's date to 22 December 2026, so that the fetchers find the files of that day,
  3. refuses every network connection,
  4. runs the module as if it had been called with python -m.

It has no effect on the project's own code, so the old and the new code can be run in the same way.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import os
import runpy
import socket
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RAW = REPO / "data" / "raw"
DAY = dt.date(2026, 12, 22)
HASHES = REPO / "data" / f"frozen_{DAY.isoformat()}.sha256"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def frozen_files() -> list[Path]:
    return sorted(p for d in RAW.glob(f"*/{DAY.isoformat()}") for p in d.iterdir() if p.is_file())


def problems() -> list[str]:
    """What differs between the raw files of the frozen day and the committed hashes; empty if nothing does."""
    want = dict(reversed(line.split("  ", 1)) for line in HASHES.read_text().splitlines())
    have = {p.relative_to(RAW).as_posix(): p for p in frozen_files()}
    return ([f"missing: {n}" for n in sorted(set(want) - set(have))]
            + [f"not in the list: {n}" for n in sorted(set(have) - set(want))]
            + [f"changed: {n}" for n in sorted(set(want) & set(have)) if sha256(have[n]) != want[n]])


def set_date() -> None:
    real = dt.date

    class Meta(type):
        def __instancecheck__(cls, x):
            return isinstance(x, real)

        def __subclasscheck__(cls, c):
            return issubclass(c, real)

    class FrozenDate(real, metaclass=Meta):
        @classmethod
        def today(cls):
            return DAY

    dt.date = FrozenDate
    import pandas as pd
    pd.Timestamp.today = classmethod(lambda cls, tz=None: cls(DAY.isoformat()))


def block_network() -> None:
    connect = socket.socket.connect

    def refuse(self, address):
        if self.family == getattr(socket, "AF_UNIX", None):   # worker processes on this machine
            return connect(self, address)
        raise OSError(f"tools/frozen.py: no network in a frozen run (connection to {address!r} refused)")

    socket.socket.connect = refuse
    os.environ["HF_HUB_OFFLINE"] = "1"


def main() -> None:
    bad = problems()
    if bad:
        raise SystemExit("The raw files are not the frozen ones:\n  " + "\n  ".join(bad[:20]))
    print(f"frozen inputs of {DAY}: {len(frozen_files())} files, all hashes match", flush=True)
    if sys.argv[1:] in ([], ["--check"]):
        return
    set_date()
    block_network()
    sys.path.insert(0, str(REPO))
    sys.argv = sys.argv[1:]
    runpy.run_module(sys.argv[0], run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main()
