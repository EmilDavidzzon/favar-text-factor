#!/usr/bin/env bash
# Commit step of .github/workflows/daily.yml.
#
# The run checks out main when it starts and takes about 20 minutes. If something is merged into main
# meanwhile, a plain push is rejected and the day's update is lost (this happened on 20 December 2026).
# So: on a rejected push, rebase the bot's commit onto the new main and push again. If the rebase
# conflicts, main changed files that this run also wrote (generated report or site files, usually), and
# this run's outputs were built from the old code: abort, and queue one fresh run on the new main
# instead (not again if this run is itself such a retry). The job then fails, and the Pages workflow
# deploys main, which does not have this run's outputs.
set -euo pipefail
git config user.name "favar-text-factor bot"
git config user.email "actions@users.noreply.github.com"
git add data/raw/MANIFEST.csv data/scores live reports report site
if git diff --cached --quiet; then echo "nothing changed"; exit 0; fi
git commit -m "Daily update $(date -u +%Y-%m-%d)"
for attempt in 1 2 3; do
  if git push origin HEAD:main; then exit 0; fi
  echo "push rejected (attempt $attempt): main moved during this run; rebasing onto it"
  git fetch origin main
  if ! git rebase origin/main; then
    git rebase --abort
    msg="main changed files that this run also wrote, so its outputs are stale"
    if [ "${RETRY:-false}" = true ]; then
      echo "::error::$msg, and this run was already a retry. Run the workflow again by hand (Actions, daily-update, Run workflow)."
    elif gh workflow run daily.yml --ref main -f retry=true; then
      echo "::error::$msg. A fresh run on the new main has been queued."
    else
      echo "::error::$msg, and queuing a fresh run failed. Run the workflow again by hand (Actions, daily-update, Run workflow)."
    fi
    exit 1
  fi
done
echo "::error::push still rejected after three rebases"
exit 1
