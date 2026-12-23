"""Run a module of this project on the input files frozen on 22 December 2026.

    python tools/frozen.py --check
    python tools/frozen.py src.models.run_sweden_favar [arguments of the module]
    python tools/frozen.py --partial src.models.run_sweden_favar      (with only a part of the files)

The corrections of 22 December 2026 (docs/SPEC.md, decisions log of that day) were all computed from one
set of files. The files are not in the repository; data/frozen_2026-12-22.sha256 holds their hashes, one
line per file under data/: every raw download of that day, and the two tables of levels that the fetch
steps build from them (processed/*_levels.csv). The levels are frozen too because the SCB step asks the
server for the description of each table on every run, so it cannot run without a network.

The script
  1. compares every file with its hash and stops if one is missing, changed or not in the list,
  2. sets today's date to 22 December 2026 for the project's modules, so that the fetchers read the
     files of that day,
  3. refuses every network connection,
  4. runs the module's main(), as python -m would.

It changes nothing in the project's code, so old and new code can be run in the same way.

With --partial files may be missing, but none may differ. A copy without the speeches and the zip files of old
FRED-MD vintages is enough for the Swedish models, for example. A module that needs a missing file stops,
because it cannot download it.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import importlib
import os
import socket
import sys
import types
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
DATA = REPO / "data"
DAY = dt.date(2026, 12, 22)
HASHES = DATA / f"frozen_{DAY.isoformat()}.sha256"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def frozen_files(data: Path = DATA) -> dict[str, Path]:
    raw = [p for d in data.glob(f"raw/*/{DAY.isoformat()}") for p in d.iterdir() if p.is_file()]
    return {p.relative_to(data).as_posix(): p for p in sorted(raw + list(data.glob("processed/*_levels.csv")))}


def problems(data: Path = DATA, hashes: Path = HASHES) -> list[str]:
    """What differs between the files and the committed hashes; empty if nothing does."""
    want = {name: h for h, name in (line.split("  ", 1) for line in hashes.read_text().splitlines())}
    have = frozen_files(data)
    return ([f"missing: {n}" for n in sorted(set(want) - set(have))]
            + [f"not in the list: {n}" for n in sorted(set(have) - set(want))]
            + [f"changed: {n}" for n in sorted(set(want) & set(have)) if sha256(have[n]) != want[n]])


class _Meta(type):
    """dt.date as the project's modules see it: real dates in every respect except today()."""

    def __call__(cls, *args, **kwargs):
        return dt.date(*args, **kwargs)

    def __getattr__(cls, name):
        return getattr(dt.date, name)

    def __instancecheck__(cls, x):
        return isinstance(x, dt.date)


class _Date(metaclass=_Meta):
    @staticmethod
    def today():
        return DAY


def set_date() -> None:
    """Only in the project's own modules: replacing datetime.date for everybody breaks pandas."""
    import pandas as pd
    proxy = types.ModuleType("datetime")
    proxy.__dict__.update(vars(dt))
    proxy.date = _Date
    for path in sorted((REPO / "src").rglob("*.py")):
        if "dt.date.today()" in path.read_text(encoding="utf-8"):
            importlib.import_module(".".join(path.relative_to(REPO).with_suffix("").parts)).dt = proxy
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
    args = sys.argv[1:]
    bad, note = problems(), ""
    if args[:1] == ["--partial"]:
        args, missing = args[1:], [b for b in bad if b.startswith("missing: ")]
        bad, note = [b for b in bad if b not in missing], f", {len(missing)} missing"
    if bad:
        raise SystemExit("The files are not the frozen ones:\n  " + "\n  ".join(bad[:20]))
    print(f"frozen inputs of {DAY}: {len(frozen_files())} files, all hashes match{note}", flush=True)
    if args in ([], ["--check"]):
        return
    sys.path.insert(0, str(REPO))
    set_date()
    block_network()
    sys.argv = args
    importlib.import_module(sys.argv[0]).main()


if __name__ == "__main__":
    main()
