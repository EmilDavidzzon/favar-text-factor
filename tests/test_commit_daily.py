"""scripts/commit_daily.sh: a daily run whose push is rejected because main moved rebases when it can,
and queues one fresh run (never more) when main changed files the run also wrote."""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="needs git")
ENV = {**os.environ, "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, check=True, capture_output=True, text=True).stdout


def setup(tmp: Path):
    git(tmp, "init", "-q", "--bare", "-b", "main", "origin.git")
    seed = tmp / "seed"
    git(tmp, "clone", "-q", "origin.git", "seed")
    for f in ["data/scores/x", "live/x", "reports/x", "report/r.txt", "site/s.txt", "docs/d.md", "data/raw/MANIFEST.csv"]:
        (seed / f).parent.mkdir(parents=True, exist_ok=True)
        (seed / f).write_text("1\n")
    (seed / "scripts").mkdir()
    shutil.copy(REPO / "scripts" / "commit_daily.sh", seed / "scripts")
    git(seed, "add", "-A")
    git(seed, "commit", "-qm", "init")
    git(seed, "push", "-q", "origin", "main")
    git(tmp, "clone", "-q", "--depth", "1", f"file://{tmp / 'origin.git'}", "work")   # as actions/checkout
    git(tmp, "clone", "-q", "origin.git", "other")
    bin_ = tmp / "bin"
    bin_.mkdir()
    (bin_ / "gh").write_text('#!/bin/sh\necho "$*" >> "$GHLOG"\n')
    (bin_ / "gh").chmod(0o755)


def merge_into_main(tmp: Path, path: str):
    other = tmp / "other"
    with (other / path).open("a") as f:
        f.write("merged\n")
    git(other, "commit", "-qam", "merged change")
    git(other, "push", "-q", "origin", "main")


def run_daily(tmp: Path, retry="false"):
    work = tmp / "work"
    with (work / "report" / "r.txt").open("a") as f:
        f.write("daily\n")
    with (work / "live" / "x").open("a") as f:
        f.write("daily\n")
    env = {**ENV, "PATH": f"{tmp / 'bin'}:{os.environ['PATH']}", "GHLOG": str(tmp / "gh.log"), "RETRY": retry}
    return subprocess.run(["bash", "scripts/commit_daily.sh"], cwd=work, env=env, capture_output=True, text=True)


def test_rebases_when_main_changed_other_files(tmp_path):
    setup(tmp_path)
    merge_into_main(tmp_path, "docs/d.md")
    r = run_daily(tmp_path)
    assert r.returncode == 0, r.stdout + r.stderr
    log = git(tmp_path / "origin.git", "log", "--format=%s", "main").split("\n")
    assert log[:2] == ["Daily update " + log[0].split()[-1], "merged change"]
    assert not (tmp_path / "gh.log").exists()


def test_queues_one_fresh_run_when_main_changed_the_same_files(tmp_path):
    setup(tmp_path)
    merge_into_main(tmp_path, "report/r.txt")
    r = run_daily(tmp_path)
    assert r.returncode == 1
    assert (tmp_path / "gh.log").read_text().strip() == "workflow run daily.yml --ref main -f retry=true"
    assert git(tmp_path / "origin.git", "log", "-1", "--format=%s", "main").strip() == "merged change"
    (tmp_path / "gh.log").unlink()
    r = run_daily(tmp_path, retry="true")   # a retry that conflicts again does not queue another
    assert r.returncode == 1 and not (tmp_path / "gh.log").exists()
