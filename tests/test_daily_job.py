"""The daily job says when it failed, and the page says when it is old (audit finding G2)."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

from src.automation import daily

REPO = Path(__file__).resolve().parents[1]
WORKFLOWS = REPO / ".github" / "workflows"


@pytest.fixture
def job(tmp_path, monkeypatch):
    """The daily script with steps that the test lets fail, in an empty folder."""
    failing = set()

    def make(name):
        def fn():
            if name in failing:
                raise RuntimeError(f"{name} is down\nsecond line")
        return fn
    for name in ("fetch_us", "fetch_sweden", "fetch_euro_area", "text", "ledger", "monthly", "report", "pdf"):
        monkeypatch.setattr(daily, name, make(name), raising=False)
    monkeypatch.setattr(daily, "STATUS", tmp_path / "site" / "data" / "status.json")
    monkeypatch.setattr(daily, "LOG", tmp_path / "run_log.md")
    return failing


def test_the_verdict_is_red_when_a_step_failed(job, capsys):
    job.update({"text", "pdf"})
    daily.main([])                      # does not fail itself: what worked is committed first
    st = json.loads(daily.STATUS.read_text())
    assert [k for k, v in st["steps"].items() if not v["ok"]] == ["text", "pdf"]
    capsys.readouterr()
    with pytest.raises(SystemExit) as e:
        daily.main(["--verdict"])
    assert e.value.code == 1
    out = capsys.readouterr().out.strip().split("\n")
    assert len(out) == 2 and all(line.startswith("::error::") for line in out) and "text is down second line" in out[0]


def test_the_verdict_is_green_when_every_step_worked(job):
    daily.main([])
    before = daily.STATUS.read_text()
    daily.main(["--verdict"])
    assert daily.STATUS.read_text() == before       # reads only


def steps(name):
    wf = yaml.safe_load((WORKFLOWS / name).read_text())
    (job,) = wf["jobs"].values()
    return job, [s.get("run", s.get("uses", "")) for s in job["steps"]]


def test_the_workflow_checks_the_ledger_then_commits_then_ends_red():
    job, runs = steps("daily.yml")
    update = next(i for i, r in enumerate(runs) if r.strip() == "python -m src.automation.daily")
    check, tests, commit, verdict = (next(i for i, r in enumerate(runs) if k in r) for k in
                                     ("src.eval.check_ledger", "pytest", "commit_daily.sh", "--verdict"))
    assert update < check < commit and update < tests < commit < verdict == len(runs) - 1
    for i in (update, check, tests, commit, verdict):      # none of these may be passed over
        assert not job["steps"][i].get("continue-on-error") and "if" not in job["steps"][i]


def test_a_missing_tex_installation_does_not_stop_the_update():
    job, runs = steps("daily.yml")
    tex = next(i for i, r in enumerate(runs) if "texlive" in r)
    update = next(i for i, r in enumerate(runs) if r.strip() == "python -m src.automation.daily")
    assert tex < update and job["steps"][tex]["continue-on-error"] is True
    assert not any("make -C report" in r for r in runs)     # the PDF is a step of the script, so a failure is named on the page


def test_pages_deploy_main_after_every_daily_run():
    job, _ = steps("pages.yml")
    assert "if" not in job
    assert job["steps"][0]["with"]["ref"] == "main"


def test_pull_requests_have_the_commit_before_for_the_ledger_check():
    job, _ = steps("tests.yml")
    assert job["steps"][0]["with"]["fetch-depth"] >= 2


# --------------------------------------------------------------------------------- the notice on the page
def notices(status, now):
    src = (REPO / "site" / "index.html").read_text()
    fn = re.search(r"^function notices\(.*?^}", src, re.S | re.M).group(0)
    code = f"{fn}\nconsole.log(JSON.stringify(notices({json.dumps(status)}, Date.parse({json.dumps(now)}))));"
    return json.loads(subprocess.run(["node", "-e", code], check=True, capture_output=True, text=True).stdout)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_page_has_plain_words_for_every_step():
    from src.automation import daily
    for s in daily.STEPS:
        (n,) = notices({"run_at": "2026-12-19T11:39Z", "steps": {s: {"ok": False}}}, "2026-12-20T11:39Z")
        assert "_" not in n and (s == "text") <= ("speeches" in n) and f"for: {s}." not in n


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_the_page_says_when_the_last_update_is_over_two_days_old():
    ok = {"run_at": "2026-12-19T11:39Z", "steps": {"fetch": {"ok": True}, "text": {"ok": True}}}
    assert notices(ok, "2026-12-20T14:00Z") == [] and notices(ok, "2026-12-21T11:39Z") == []
    (n,) = notices(ok, "2026-12-21T11:40Z")
    assert "2026-12-19" in n and "2 days ago" in n
    (n,) = notices(ok, "2027-07-01T00:00Z")
    assert "193 days ago" in n
    bad = {"run_at": "2026-12-19T11:39Z", "steps": {"fetch_us": {"ok": False}, "text": {"ok": True}, "pdf": {"ok": False}}}
    (n,) = notices(bad, "2026-12-20T11:39Z")
    assert "failed for: US data, report PDF." in n
    assert len(notices(bad, "2026-12-24T11:39Z")) == 2
    assert notices(None, "2026-12-24T11:39Z") == []
