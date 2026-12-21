#!/usr/bin/env bash
set -euo pipefail

repo=${1:-}
if [[ ! $repo =~ ^[A-Za-z0-9-]+/[A-Za-z0-9_.-]+$ ]]; then
  printf 'Usage: bash tools/publish_github_pages.sh OWNER/REPO\n' >&2
  exit 2
fi

for command in gh git; do
  if ! command -v "$command" >/dev/null; then
    printf '%s is required. Run this script in a terminal with Git and GitHub CLI.\n' "$command" >&2
    exit 1
  fi
done

if ! gh auth status --hostname github.com >/dev/null 2>&1; then
  gh auth login --hostname github.com --git-protocol https --web --scopes workflow
fi

login=$(gh api --hostname github.com user --jq .login)
if [[ ${repo%%/*} != "$login" ]]; then
  printf 'GitHub CLI is signed in as %s. Switch to %s and rerun.\n' "$login" "${repo%%/*}" >&2
  exit 1
fi

api() {
  gh api --hostname github.com -H 'X-GitHub-Api-Version: 2026-03-10' "$@"
}

project=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
branch=$(api "repos/$repo" --jq .default_branch)
checkout=$(mktemp -d)
trap 'rm -rf -- "$checkout"' EXIT
git_auth=(git -c credential.helper= -c 'credential.helper=!gh auth git-credential')
"${git_auth[@]}" clone "https://github.com/$repo.git" "$checkout"

if git -C "$checkout" rev-parse --verify HEAD >/dev/null 2>&1; then
  git -C "$checkout" switch "$branch"
else
  git -C "$checkout" symbolic-ref HEAD "refs/heads/$branch"
fi

mkdir -p "$checkout/.github/workflows" "$checkout/public" "$checkout/tools"
cp -R "$project/public/." "$checkout/public/"
cp "$project/.github/workflows/pages.yml" "$checkout/.github/workflows/"
cp "$project/README.md" "$project/DEVELOPMENT.md" "$checkout/"
cp "$project"/tools/*.py "$project/tools/word_readings.csv" "$project/tools/publish_github_pages.sh" "$checkout/tools/"
git -C "$checkout" add -- public .github/workflows/pages.yml README.md DEVELOPMENT.md tools

pushed_site=false
if ! git -C "$checkout" diff --cached --quiet -- public .github/workflows/pages.yml tools/version_release.py tools/verify_pages.py; then
  pushed_site=true
fi
if ! git -C "$checkout" diff --cached --quiet; then
  account_id=$(api user --jq .id)
  git -C "$checkout" -c user.name="$login" \
    -c user.email="$account_id+$login@users.noreply.github.com" commit -m 'Publish Bangla Practice'
  if ! "${git_auth[@]}" -C "$checkout" push origin "HEAD:refs/heads/$branch"; then
    printf 'If GitHub reports a missing workflow scope, run gh auth refresh --hostname github.com --scopes workflow and retry.\n' >&2
    exit 1
  fi
fi

pages="repos/$repo/pages"
pages_configured=false
if settings=$(api "$pages" --jq .build_type 2>&1); then
  if [[ $settings != workflow ]]; then
    api --method PUT "$pages" -f build_type=workflow
  else
    pages_configured=true
  fi
elif [[ $settings == *'HTTP 404'* ]]; then
  api --method POST "$pages" -f build_type=workflow >/dev/null
else
  printf '%s\n' "$settings" >&2
  exit 1
fi

workflow="repos/$repo/actions/workflows/pages.yml"
commit=$(git -C "$checkout" rev-parse HEAD)
run_id=''
if $pages_configured; then
  lookups=1
  if $pushed_site; then lookups=6; fi
  for ((attempt=1; attempt<=lookups; attempt++)); do
    run_id=$(api --method GET "$workflow/runs" -f head_sha="$commit" -F per_page=10 \
      --jq '[.workflow_runs[] | select(.status != "completed" or .conclusion == "success")][0].id // empty' 2>/dev/null) || run_id=''
    if [[ -n $run_id ]]; then break; fi
    if (( attempt < lookups )); then sleep 3; fi
  done
fi

if [[ -z $run_id ]]; then
  for attempt in {1..6}; do
    if run_id=$(api --method POST "$workflow/dispatches" \
        -f ref="$branch" --jq .workflow_run_id 2>&1); then
      break
    fi
    if [[ $run_id != *'HTTP 404'* || $attempt == 6 ]]; then
      printf '%s\n' "$run_id" >&2
      exit 1
    fi
    sleep 3
  done
fi
if [[ ! $run_id =~ ^[0-9]+$ ]]; then
  printf 'GitHub did not return a deployment run ID. Check https://github.com/%s/actions\n' "$repo" >&2
  exit 1
fi
printf 'GitHub Actions run: https://github.com/%s/actions/runs/%s\n' "$repo" "$run_id"
deadline=$((SECONDS + 720))
last_status=''
while (( SECONDS < deadline )); do
  if result=$(api "repos/$repo/actions/runs/$run_id" --jq '[.status, (.conclusion // "")] | join("/")' 2>&1); then
    if [[ $result != "$last_status" ]]; then
      printf 'Run status: %s\n' "${result%/}"
      last_status=$result
    fi
    case $result in
      completed/success) api "$pages" --jq .html_url; exit ;;
      completed/*) GH_PAGER=cat gh run view "$run_id" --repo "$repo" --log-failed >&2 || true; exit 1 ;;
    esac
  elif [[ $result != *'HTTP 404'* ]]; then
    printf '%s\n' "$result" >&2
    exit 1
  fi
  sleep 5
done
printf 'Stopped waiting after 12 minutes. The run can continue on GitHub.\n' >&2
exit 1
