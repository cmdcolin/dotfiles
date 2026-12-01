#!/usr/bin/env bash
input=$(cat)
if [[ $input == *worktree* ]] && command -v python3 >/dev/null; then
  printf '%s' "$input" | python3 -I "$(dirname "$0")/refuse_sibling_worktree.py"
  if [[ $? == 42 ]]; then
    exit 2
  fi
fi
exit 0
