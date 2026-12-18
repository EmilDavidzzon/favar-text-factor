#!/usr/bin/env bash
# Commit resumable outputs of long jobs (forecast origins, FinBERT year files) with a fresh heartbeat.
set -e
cd "$(dirname "$0")/.."
.venv/bin/python tools/progress.py --log "${1:-checkpoint}" > /dev/null
git add docs/PROGRESS.md reports/results/forecasts data/scores/finbert 2>/dev/null || true
if ! git diff --cached --quiet; then
  git commit -q -m "Checkpoint: ${1:-resumable outputs of long jobs}

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
Claude-Session: https://claude.ai/code/session_01MqGBGzULgV2XU7Gxe2XXT5"
  for i in 1 2 3; do git push -q origin claude/overnight-build && break || sleep $((i * 5)); done
fi
git log --oneline -1
