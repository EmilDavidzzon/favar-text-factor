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
     files of that day, and hides the raw files of every other day and their lines in MANIFEST.csv,
  3. refuses every network connection,
  4. runs the module's main(), as python -m would.

It changes nothing in the project's code, so old and new code can be run in the same way.

With --partial files may be missing, but none may differ. A copy without the speeches and the zip files of old
FRED-MD vintages is enough for the Swedish models, for example. A module that needs a missing file stops,
because it cannot download it.

The speech scores in data/scores are in the repository, and the daily job goes on changing them. The script says so
when they are not those that the corrected results were computed with. The models with speeches then give other numbers.
The scores of 22 December are in the git history.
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
# the speech scores that the corrected results were computed with; src.text.run_text made them from the frozen speeches
SCORES = {"scores/monthly_factors.csv": "7f25f26e7c580a59f2afaca266036d368d6d9783711b0eaa0527e7f433e0ff2a",
          "scores/speech_scores.csv": "aee8d983123e907040bb5b7dd0a1e25dbd90efba7a4be1701f4e45ab64a54d39"}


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


def changed_scores() -> list[str]:
    return [f"data/{name}" for name, h in SCORES.items() if not (DATA / name).exists() or sha256(DATA / name) != h]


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


def modules_with(text: str) -> list:
    """The project's modules that have this text in their code."""
    return [importlib.import_module(".".join(p.relative_to(REPO).with_suffix("").parts))
            for p in sorted((REPO / "src").rglob("*.py")) if text in p.read_text(encoding="utf-8")]


def set_date() -> None:
    """Only in the project's own modules: replacing datetime.date for everybody breaks pandas."""
    import pandas as pd
    proxy = types.ModuleType("datetime")
    proxy.__dict__.update(vars(dt))
    proxy.date = _Date
    for module in modules_with("dt.date.today()"):
        module.dt = proxy
    pd.Timestamp.today = classmethod(lambda cls, tz=None: cls(DAY.isoformat()))


def of_another_day(path: Path) -> bool:
    """True for data/raw/<source>/<day>/... if the day is not that of the frozen files."""
    raw = DATA / "raw"
    return path.is_relative_to(raw) and len(path.relative_to(raw).parts) > 2 and path.relative_to(raw).parts[1] != DAY.isoformat()


def hide_other_days() -> None:
    """Some fetchers take the newest copy of a file, whatever its day. They find it in the manifest, to which the daily
    job goes on adding, or with glob. With a partial copy another day's file would stand in for a missing one."""
    for module in modules_with("def read_manifest("):
        module.read_manifest = lambda *args, read=module.read_manifest: [r for r in read(*args) if r["download_date"] == DAY.isoformat()]
    glob = Path.glob
    Path.glob = lambda self, *args, **kwargs: (p for p in glob(self, *args, **kwargs) if not of_another_day(p))


def block_network() -> None:
    connect = socket.socket.connect

    def refuse(self, address):
        if self.family == getattr(socket, "AF_UNIX", None):   # worker processes on this machine
            return connect(self, address)
        raise OSError(f"tools/frozen.py: no network in a frozen run (connection to {address!r} refused)")

    socket.socket.connect = refuse
    os.environ["HF_HUB_OFFLINE"] = "1"


def prepare() -> None:
    sys.path.insert(0, str(REPO))
    set_date()
    hide_other_days()
    block_network()


def main() -> None:
    args = sys.argv[1:]
    bad, note = problems(), ""
    if args[:1] == ["--partial"]:
        args, missing = args[1:], [b for b in bad if b.startswith("missing: ")]
        bad, note = [b for b in bad if b not in missing], f", {len(missing)} missing"
    if bad:
        raise SystemExit("The files are not the frozen ones:\n  " + "\n  ".join(bad[:20]))
    print(f"frozen inputs of {DAY}: {len(frozen_files())} files, all hashes match{note}", flush=True)
    if scores := changed_scores():
        print(f"note: not the speech scores that the corrected results were computed with: {', '.join(scores)}", flush=True)
    if args in ([], ["--check"]):
        return
    prepare()
    sys.argv = args
    importlib.import_module(sys.argv[0]).main()


if __name__ == "__main__":
    main()
elif __name__ == "__mp_main__":   # a worker process that starts from scratch, as on macOS and Windows
    prepare()
