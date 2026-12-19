#!/usr/bin/env bash
# Check the deployment after PR #2 is merged into main: settings, the latest daily-update run,
# whether it committed, and whether the Pages site and the report PDF answer with HTTP 200.
#
#   scripts/verify_deploy.sh            (needs gh, logged in with access to the repository, and curl)
#
# Exit code 0 when everything checks out, 1 when something needs attention, 2 when gh cannot read the repository.
set -u
REPO="${REPO:-EmilDavidzzon/favar-text-factor}"
PAGES_URL="${PAGES_URL:-https://emildavidzzon.github.io/favar-text-factor/}"
status=0
bad() { echo "  PROBLEM: $*"; status=1; }
# gh api prints the error body on stdout when a request fails; return nothing in that case
q() { local out; out=$(gh api "$@" 2>/dev/null) || return 1; printf '%s' "$out"; }

echo "== Settings"
default=$(q "repos/$REPO" --jq .default_branch) || { echo "gh cannot read $REPO (run gh auth login)"; exit 2; }
echo "  default branch: $default"; [ "$default" = main ] || bad "set main as the default branch (Settings, General)"
perm=$(q "repos/$REPO/actions/permissions/workflow" --jq .default_workflow_permissions)
echo "  workflow permissions: ${perm:-unknown}"; [ "$perm" = write ] || bad "Settings, Actions, General, Workflow permissions: Read and write"
pages=$(q "repos/$REPO/pages" --jq .build_type)
echo "  Pages build type: ${pages:-not enabled}"; [ "$pages" = workflow ] || bad "Settings, Pages, Source: GitHub Actions"
if q "repos/$REPO/actions/secrets" --jq '.secrets[].name' | grep -qx FRED_API_KEY; then
  echo "  secret FRED_API_KEY: present"
else
  bad "add the repository secret FRED_API_KEY (Settings, Secrets and variables, Actions), or gh lacks admin rights to list secrets"
fi

echo "== Latest daily-update run"
if ! run=$(q "repos/$REPO/actions/workflows/daily.yml/runs?per_page=1" \
      --jq '.workflow_runs[0] | select(.) | [.id, .status, (.conclusion // "none"), .created_at, .event, .html_url] | @tsv'); then
  bad "cannot read the daily-update runs (the workflow file is not on the default branch yet?)"
elif [ -z "$run" ]; then
  bad "no daily-update run yet: run it once by hand from the Actions tab"
else
  IFS=$'\t' read -r id st concl created event url <<<"$run"
  echo "  run $id ($event), started $created: $st, $concl"
  echo "  $url"
  if [ "$st" != completed ]; then
    bad "the run has not finished; run this script again later"
  elif [ "$concl" != success ]; then
    bad "the run failed; failing steps:"
    q "repos/$REPO/actions/runs/$id/jobs" --jq '.jobs[].steps[] | select(.conclusion == "failure") | "    - " + .name'
  else
    commit=$(q "repos/$REPO/commits?sha=main&since=$created&per_page=30" \
             --jq '[.[] | select(.commit.message | startswith("Daily update"))][0] | select(.) | .sha[0:7] + " " + .commit.message')
    if [ -n "$commit" ]; then
      echo "  committed: $commit"
    else
      reason=$(gh run view "$id" -R "$REPO" --log 2>/dev/null | grep -E -o "nothing changed|no new monthly data; FAVARs not re-estimated" | sort -u | tr '\n' ';')
      echo "  no commit from this run. Reason in the log: ${reason:-not found; open the run above}"
    fi
  fi
fi

echo "== Latest pages run"
q "repos/$REPO/actions/workflows/pages.yml/runs?per_page=1" \
  --jq '.workflow_runs[0] | select(.) | "  \(.event): \(.status), \(.conclusion // "none") \(.created_at)\n  \(.html_url)"' || echo "  cannot read the pages runs"

echo "== Site"
for u in "$PAGES_URL" "${PAGES_URL%/}/report.pdf" "${PAGES_URL%/}/data/updated.json"; do
  code=$(curl -s -o /dev/null -L --max-time 30 -w "%{http_code}" "$u")
  echo "  $code $u"
  [ "$code" = 200 ] || bad "$u answered $code"
done
if [ "$status" = 0 ]; then echo "All checks passed."; else echo "Some checks need attention (see PROBLEM lines)."; fi
exit "$status"
