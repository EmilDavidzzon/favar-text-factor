"""Update docs/PROGRESS.md: heartbeat, task state, next step, log line. Usage:
progress.py [--task T1 --state done --note '...'] [--next '...'] [--log '...'] [--status DONE]"""
import argparse, datetime as dt, re
from pathlib import Path
ap = argparse.ArgumentParser()
ap.add_argument("--task"); ap.add_argument("--state"); ap.add_argument("--note")
ap.add_argument("--next"); ap.add_argument("--log"); ap.add_argument("--status")
a = ap.parse_args()
p = Path("docs/PROGRESS.md"); s = p.read_text()
hb = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
s = re.sub(r"^heartbeat: .*$", f"heartbeat: {hb}", s, flags=re.M)
if a.status: s = re.sub(r"^status: .*$", f"status: {a.status}", s, flags=re.M)
if a.next: s = re.sub(r"^next_step: .*$", f"next_step: {a.next}", s, flags=re.M)
if a.task:
    lines = s.split("\n")
    for i, l in enumerate(lines):
        if l.startswith(f"| {a.task} "):
            cells = [c.strip() for c in l.strip("|").split("|")]
            if a.state: cells[1] = a.state
            if a.note is not None: cells[2] = a.note
            lines[i] = "| " + " | ".join(cells) + " |"
    s = "\n".join(lines)
if a.log:
    run = re.search(r"^run_id: (.*)$", s, flags=re.M).group(1)
    s = s.rstrip("\n") + f"\n- {hb} {run}: {a.log}\n"
p.write_text(s)
print("heartbeat", hb)
