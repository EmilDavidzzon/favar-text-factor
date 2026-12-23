# Working documents of the build, 18 to 22 December 2026

These files steered the work while it was going on. They were moved here on 23 December 2026, are not kept up to date, and nothing in the project reads them. Where one of them and the decisions log disagree, the log is right.

| File | What it was | What to read now |
|---|---|---|
| `RUNBOOK.md` | Instructions for the runs that Claude did without anyone at the keyboard, with the protocol for choices that nobody was there to make (section 4) | [`docs/SPEC.md`](../SPEC.md): each entry of the decisions log names the rule behind it |
| `PROGRESS.md` | Task list and heartbeat of those runs. Tasks marked "doing" or "not yet run" were finished later | the decisions log |
| `MORNING.md` | Status on 20 December and what was left for Emil | [`README.md`](../../README.md); human labels are in [`docs/labelling_instructions.md`](../labelling_instructions.md) |
| `REWRITE_GUIDE.md` | Notes for the 13 paragraphs that Emil then wrote, with the numbers of 19 December | [`docs/REWRITE_2.md`](../REWRITE_2.md) |
| `LITERATURE.md` | First list of sources, before they were checked | [`docs/READING_LIST.md`](../READING_LIST.md) and `report/citation_audit.md` |
| `progress.py`, `checkpoint.sh` | Scripts that kept `PROGRESS.md` | nothing |

Comments in `config/` and `src/` that say "RUNBOOK section 5" mean `RUNBOOK.md` here. The configuration files are left as they are because their hashes are part of the record.

One statement in `LITERATURE.md` is wrong. It says that Table 1 of the working paper by Bernanke, Boivin and Eliasz and Table I of the published article report different measures. Both report the same R2, equal to three decimals (decisions log, 19 December 2026, "comparison with the published version of BBE").
