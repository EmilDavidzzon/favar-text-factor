#!/usr/bin/env bash
# Check the deployment after PR #2 is merged into main: settings, the latest daily-update run,
# whether it committed, and whether the Pages site and the report PDF answer with HTTP 200.
#
#   scripts/verify_deploy.sh            (needs gh, logged in with access to the repository, and curl)
#
# A check whose request is refused or gets no answer (no admin rights, a proxy, no network) is
# reported as "could not check", not as a problem: it says nothing about the deployment.
#
# Exit code 0 when everything checks out, 1 when something needs attention, 2 when gh cannot read
# the repository, 3 when nothing needs attention but some checks could not be run.
set -u
REPO="${REPO:-EmilDavidzzon/favar-text-factor}"
PAGES_URL="${PAGES_URL:-https://emildavidzzon.github.io/favar-text-factor/}"
status=0
unchecked=0
ERRF=$(mktemp)
trap 'rm -f "$ERRF"' EXIT
bad() { echo "  PROBLEM: $*"; status=1; }
cannot() { echo "  could not check $1: ${2:-no reason given}"; unchecked=$((unchecked + 1)); }
# gh api prints the error body on stdout when a request fails; return nothing in that case and keep
# gh's one-line error (for example "Not Found (HTTP 404)") for why()
q() { local out; out=$(gh api "$@" 2>"$ERRF") || return 1; printf '%s\n' "$out"; }
why() { sed -n 's/^gh: //p' "$ERRF" | head -n 1; }
not_found() { grep -q "HTTP 404" "$ERRF"; }

echo "== Settings"
default=$(q "repos/$REPO" --jq .default_branch) || { echo "gh cannot read $REPO (run gh auth login): $(why)"; exit 2; }
echo "  default branch: $default"; [ "$default" = main ] || bad "set main as the default branch (Settings, General)"
if perm=$(q "repos/$REPO/actions/permissions/workflow" --jq .default_workflow_permissions); then
  echo "  workflow permissions: $perm"; [ "$perm" = write ] || bad "Settings, Actions, General, Workflow permissions: Read and write"
else
  cannot "the workflow permissions" "$(why)"
fi
if pages=$(q "repos/$REPO/pages" --jq .build_type); then
  echo "  Pages build type: $pages"; [ "$pages" = workflow ] || bad "Settings, Pages, Source: GitHub Actions"
elif not_found; then
  bad "Pages is not enabled: Settings, Pages, Source: GitHub Actions"
else
  cannot "the Pages settings" "$(why)"
fi
if secrets=$(q "repos/$REPO/actions/secrets" --jq '.secrets[].name'); then
  if grep -qx FRED_API_KEY <<<"$secrets"; then
    echo "  secret FRED_API_KEY: present"
  else
    bad "add the repository secret FRED_API_KEY (Settings, Secrets and variables, Actions)"
  fi
else
  cannot "the secret FRED_API_KEY (listing secrets needs admin rights)" "$(why)"
fi

echo "== Latest daily-update run"
if ! run=$(q "repos/$REPO/actions/workflows/daily.yml/runs?per_page=1" \
      --jq '.workflow_runs[0] | select(.) | [.id, .status, (.conclusion // "none"), .created_at, .event, .html_url, ((now - (.created_at | fromdateiso8601)) / 86400 | floor)] | @tsv'); then
  if not_found; then
    bad "no daily-update workflow on the default branch"
  else
    cannot "the daily-update runs" "$(why)"
  fi
elif [ -z "$run" ]; then
  bad "no daily-update run yet: run it once by hand from the Actions tab"
else
  IFS=$'\t' read -r id st concl created event url age <<<"$run"
  echo "  run $id ($event), started $created: $st, $concl"
  echo "  $url"
  [ "$age" -lt 2 ] || bad "that was $age days ago, and it should run every day: see whether the workflow is still switched on (Actions, daily-update)"
  if [ "$st" != completed ]; then
    bad "the run has not finished; run this script again later"
  elif [ "$concl" != success ]; then
    bad "the run failed; failing steps:"
    q "repos/$REPO/actions/runs/$id/jobs" --jq '.jobs[].steps[] | select(.conclusion == "failure") | "    - " + .name' \
      || cannot "the failing steps" "$(why)"
  elif commit=$(q "repos/$REPO/commits?sha=main&since=$created&per_page=30" \
             --jq '[.[] | select(.commit.message | startswith("Daily update"))][0] | select(.) | .sha[0:7] + " " + .commit.message'); then
    if [ -n "$commit" ]; then
      echo "  committed: $commit"
    else
      reason=$(gh run view "$id" -R "$REPO" --log 2>/dev/null | grep -E -o "nothing changed|no new monthly data; FAVARs not re-estimated" | sort -u | tr '\n' ';')
      echo "  no commit from this run. Reason in the log: ${reason:-not found; open the run above}"
    fi
  else
    cannot "whether the run committed" "$(why)"
  fi
fi

echo "== Latest pages run"
q "repos/$REPO/actions/workflows/pages.yml/runs?per_page=1" \
  --jq '.workflow_runs[0] | select(.) | "  \(.event): \(.status), \(.conclusion // "none") \(.created_at)\n  \(.html_url)"' \
  || cannot "the pages runs" "$(why)"

echo "== Site"
for u in "$PAGES_URL" "${PAGES_URL%/}/report.pdf" "${PAGES_URL%/}/data/updated.json"; do
  # curl reports 000 when no HTTP answer came back at all (DNS, proxy, timeout); that is not a 404
  code=$(curl -sS -o /dev/null -L --max-time 30 -w "%{http_code}" "$u" 2>"$ERRF")
  if [ "$code" = 000 ]; then
    cannot "$u" "no HTTP answer ($(sed 's/^curl: //' "$ERRF" | head -n 1))"
    continue
  fi
  echo "  $code $u"
  [ "$code" = 200 ] || bad "$u answered $code"
done

if [ "$status" != 0 ]; then
  echo "Some checks need attention (see PROBLEM lines)."
  [ "$unchecked" = 0 ] || echo "$unchecked more could not be run (see 'could not check' lines)."
  exit 1
fi
if [ "$unchecked" != 0 ]; then
  echo "No problems found, but $unchecked checks could not be run (see 'could not check' lines)."
  exit 3
fi
echo "All checks passed."
exit 0
