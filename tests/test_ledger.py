"""The live forecast ledger is append-only: compared with the commits before, not only with its own hash file (audit finding A10)."""
import csv
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from src.eval import check_ledger, live
from src.eval.live import FCST, FIELDS, HASH, row_hash

REPO = Path(__file__).resolve().parents[1]
needs_git = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def test_ledger_rows_unchanged():
    with FCST.open() as f:
        rows = list(csv.DictReader(f))
    hashes = HASH.read_text().split()
    assert len(rows) == len(hashes), "every ledger row needs its hash, and every hash its row"
    for i, h in enumerate(hashes):
        assert row_hash({k: rows[i][k] for k in FIELDS}) == h, f"ledger row {i + 2} changed"


def test_row_hash_detects_change(tmp_path):
    r = {k: "x" for k in FIELDS}
    h = row_hash(r)
    r["forecast"] = "y"
    assert row_hash(r) != h


@needs_git
@pytest.mark.parametrize("commit", ["HEAD", "HEAD^1"])
def test_ledger_extends_the_commits_before(commit):
    """HEAD is the state before a daily run; in the test run of a pull request HEAD^1 is main."""
    if subprocess.run(["git", "rev-parse", "-q", "--verify", commit + "^{commit}"], cwd=REPO, capture_output=True).returncode:
        pytest.skip(f"no commit {commit} here")
    assert check_ledger.problems(commit) == []


# --------------------------------------------------------------------------------- the check itself, on a scratch repository
def row(origin, model="AR", country="us", forecast="1.5"):
    return dict(zip(FIELDS, [country, origin, "2026-10", "ip", "1", model, forecast, "0" * 64, "2026-12-01T00:00:00Z"]))


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """A repository whose last commit holds a ledger of two rows, a score and a release date."""
    folder = tmp_path / "live"
    monkeypatch.setattr(live, "LIVE", folder)
    monkeypatch.setattr(live, "FCST", folder / "forecasts.csv")
    monkeypatch.setattr(live, "HASH", folder / "forecasts.sha256")
    live.append([row("2026-11"), row("2026-11", "DI")])
    (folder / "scores.csv").write_text("country,origin\nus,2026-11\n")
    (folder / "first_releases.csv").write_text("series,month,first_release\nINDPRO,2026-11,2026-12-16\n")
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "ledger"]):
        subprocess.run(["git", *args], cwd=tmp_path, env=ENV, check=True)
    return tmp_path


def rewrite(repo, rows):
    for f in ("forecasts.csv", "forecasts.sha256"):
        (repo / "live" / f).unlink()
    live.append(rows)


@needs_git
def test_new_rows_at_a_later_origin_pass(repo):
    live.append([row("2026-12"), row("2026-12", "DI")])
    with (repo / "live" / "scores.csv").open("a") as f:
        f.write("us,2026-12\n")
    assert check_ledger.problems("HEAD", repo) == []


@needs_git
@pytest.mark.parametrize("change, message", [
    (lambda r: rewrite(r, [row("2026-11", forecast="9"), row("2026-11", "DI", forecast="9")]), "forecasts.csv"),      # rewritten and hashed again
    (lambda r: rewrite(r, [row("2026-11", "DI")]), "forecasts.csv"),                                                  # a row taken out of both files
    (lambda r: (r / "live" / "forecasts.csv").unlink(), "forecasts.csv"),
    (lambda r: (r / "live" / "forecasts.sha256").unlink(), "forecasts.sha256"),
    (lambda r: (r / "live" / "forecasts.sha256").write_text(""), "forecasts.sha256"),
    (lambda r: (r / "live" / "scores.csv").write_text("country,origin\n"), "scores.csv"),
    (lambda r: (r / "live" / "first_releases.csv").unlink(), "first_releases.csv"),
    (lambda r: live.append([row("2026-10")]), "2026-10"),                                                              # an origin before the last one
    (lambda r: live.append([row("2026-11", "RF")]), "2026-11"),                                                        # the last origin once more
])
def test_any_other_change_is_reported(repo, change, message):
    change(repo)
    found = check_ledger.problems("HEAD", repo)
    assert found and any(message in p for p in found), found


@needs_git
def test_a_row_without_its_hash_is_reported(repo):
    """A crash between the two writes used to pass on that day and fail a month later."""
    hashes = live.HASH.read_text()
    live.append([row("2026-12")])
    live.HASH.write_text(hashes)
    assert any("3 rows and 2 hashes" in p for p in check_ledger.problems("HEAD", repo))


@needs_git
def test_the_command_fails_on_a_changed_ledger_and_on_an_unknown_commit(repo, monkeypatch, capsys):
    monkeypatch.setattr(check_ledger, "REPO", repo)
    assert check_ledger.main(["HEAD"]) == 0
    (repo / "live" / "forecasts.csv").unlink()
    assert check_ledger.main(["HEAD"]) == 1
    assert "::error::" in capsys.readouterr().out
    with pytest.raises(RuntimeError, match="no-such-commit"):   # never a silent pass
        check_ledger.main(["no-such-commit"])
