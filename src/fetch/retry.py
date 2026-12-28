"""Ask a server again when it does not answer.

One timeout among the hundred or so requests of a daily run used to stop the step (audit finding G5). Every fetcher now
sends its requests through with_retries, except src/fetch/fred_api.py: its addresses hold the API key, so it keeps
a loop of its own that never passes on an error message with an address in it.
"""

from __future__ import annotations

import time

import requests

PASSING = (429, 500, 502, 503, 504)   # too many requests, or a fault on the server's side
BROKEN = (requests.Timeout, requests.ConnectionError, requests.exceptions.ChunkedEncodingError)


def with_retries(send, tries: int = 4, wait: float = 5.0, passing: tuple[int, ...] = PASSING):
    """The result of send(), called up to `tries` times.

    It is called again after a timeout, a broken connection or an answer in `passing`, after pauses of 1, 2, 3 ... times
    `wait` seconds. The last failure is raised, or the last answer returned, as it is: whether an answer is good
    enough is for the caller to say. Anything else, a 404 for example, is final the first time.
    """
    for n in range(1, tries + 1):
        try:
            r = send()
            problem = f"HTTP {r.status_code}" if getattr(r, "status_code", None) in passing else ""
            if not problem or n == tries:
                return r
        except requests.HTTPError as e:
            if n == tries or e.response is None or e.response.status_code not in passing:
                raise
            problem = f"HTTP {e.response.status_code}"
        except BROKEN as e:
            if n == tries:
                raise
            problem = type(e).__name__
        print(f"no answer ({problem}); trying again, {n} of {tries - 1}", flush=True)
        time.sleep(wait * n)
