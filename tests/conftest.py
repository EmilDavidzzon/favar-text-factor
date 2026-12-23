"""Shared by all tests. Nobody waits: the fetchers pause between requests and before they try again. And no test writes the
day of an estimation into the committed file: a test that ran a model script with made-up chains once did that."""
import shutil
import time

import pytest

from src.report import estimated


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    """The pauses that the code asked for, in seconds; none of them is taken."""
    asked: list[float] = []
    monkeypatch.setattr(time, "sleep", asked.append)
    return asked


@pytest.fixture(autouse=True)
def copy_of_the_dates(monkeypatch, tmp_path_factory):
    copy = tmp_path_factory.mktemp("dates") / "estimated.json"
    shutil.copy(estimated.FILE, copy)
    monkeypatch.setattr(estimated, "FILE", copy)
