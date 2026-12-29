#!/bin/bash
# Before a push that changes references/, runs the reference tools' tests and replays every study's
# recorded evidence; before one that changes a study, checks every labelled Bible quotation. Any
# failure stops the push. GitHub cannot run these: most need out/bible-text.db, which is not in the repo.
#
# Install once per clone:  ln -s ../../utils/pre_push.sh .git/hooks/pre-push
#
# The commit being pushed is tested in a temporary clone. The working folder may hold changes that
# are not in the push, and a file left out of the commit would pass here and be missing on main.
set -euo pipefail

# git sets these for a hook, and they would point the clone's git commands back at this repo
unset GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_PREFIX
main=$(git worktree list --porcelain | sed -n '1s/^worktree //p')
build=$main/references/build
temp=$(mktemp -d "${TMPDIR:-/tmp}/pre-push.XXXXXX")

finish() {
  local status=$?
  rm -rf "${temp:?}"
  [[ $status -eq 0 ]] || echo "Push stopped: see above. To push without this check: git push --no-verify" >&2
}
trap finish EXIT

test_commit() {
  local sha=$1 clone=$temp/$1 path
  git clone -q --shared --no-checkout "$main" "$clone"
  git -C "$clone" -c advice.detachedHead=false checkout -q "$sha"
  # what the tests read that is not in the commit: the submodules and the built databases
  git -C "$clone" ls-files -s | awk -F'\t' '/^160000/ {print $2}' | while IFS= read -r path; do
    rmdir "$clone/$path"
    ln -s "$main/$path" "$clone/$path"
  done
  ln -s "$build/out" "$clone/references/build/out"
  cd "$clone/references/build"
  # separate reads of the same database, so they run side by side; the slowest sets the time
  local pids=() names=() failed=0 i
  start() {
    local name=$1; shift
    "$@" </dev/null >"$temp/$name.log" 2>&1 &
    pids+=($!); names+=("$name")
  }
  start quotations "$build/.venv/bin/python" quotation_check.py
  if [[ $2 == references ]]; then
    start undefined-names uvx ruff check -q --isolated --select F821,F811,E9 . ../../utils ../../hooks
    start evidence "$build/.venv/bin/python" verify_claims.py --only-evidence
    start tests "$build/.venv/bin/python" -m pytest -q --tb=short -p no:cacheprovider
  fi
  for i in "${!pids[@]}"; do
    if wait "${pids[$i]}"; then
      echo "ok: ${names[$i]}: $(tail -n 1 "$temp/${names[$i]}.log")"
    else
      failed=1
      echo "FAILED: ${names[$i]}"
      grep -A 2 -E "FAIL|\[(words|verse|version|capitals)\]" "$temp/${names[$i]}.log" | head -n 40 || true
      tail -n 25 "$temp/${names[$i]}.log"
    fi
  done
  cd "$main"
  return "$failed"
}

while read -r _ sha _ remote_sha; do
  [[ $sha =~ ^0+$ ]] && continue  # deleting a branch
  # a new branch, or a remote commit not fetched yet, has nothing here to compare with
  git cat-file -e "$remote_sha^{commit}" 2>/dev/null || remote_sha=$(git merge-base origin/main "$sha")
  if ! git diff --quiet "$remote_sha" "$sha" -- references utils/pre_push.sh; then
    changed=references
  elif ! git diff --quiet "$remote_sha" "$sha" -- docs/content; then
    changed=studies
  else
    continue
  fi

  # without it nearly every test is skipped, which would look like a pass
  [[ -f $build/out/bible-text.db ]] || { echo "$build/out/bible-text.db is missing" >&2; exit 1; }
  echo "Checking ${sha:0:8} (about a minute, or a few seconds when only studies changed)..." >&2
  test_commit "$sha" "$changed" >&2
done
