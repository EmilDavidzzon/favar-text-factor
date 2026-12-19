"""Download Crossref abstracts for the DOIs in references.bib into a local, gitignored cache.

Used to check each claim cited in the report against the abstract (see report/refs/claims.md).
The abstracts themselves are not committed.
"""
import json
import re
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "report" / "refs" / "local_abstracts.json"


def main():
    bib = (ROOT / "report" / "references.bib").read_text()
    keys = re.findall(r"@\w+\{([^,]+),", bib)
    dois = dict(re.findall(r"@\w+\{([^,]+),(?:(?!\n@).)*?doi = \{([^}]+)\}", bib, flags=re.S))
    cache = json.loads(OUT.read_text()) if OUT.exists() else {}
    for k in keys:
        if k in cache or k not in dois:
            continue
        for pause in (1, 5, 15, 45):
            r = requests.get(f"https://api.crossref.org/works/{dois[k]}", timeout=60,
                             headers={"User-Agent": "favar-text-factor reference check (python-requests)"})
            if r.status_code != 429:
                break
            time.sleep(pause)
        time.sleep(1)
        ab = r.json()["message"].get("abstract", "") if r.status_code == 200 else ""
        cache[k] = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", ab)).strip()
        print(k, len(cache[k]))
    OUT.write_text(json.dumps(cache, indent=1))
    print("with abstract:", sum(bool(v) for v in cache.values()), "of", len(cache))


if __name__ == "__main__":
    main()
