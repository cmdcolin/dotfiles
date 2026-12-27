#!/usr/bin/env bash
command -v jq >/dev/null || exit 0
cmd=$(jq -r '.tool_input.command // empty' 2>/dev/null) || exit 0
[ -n "$cmd" ] || exit 0

start='(^|[;&|(]|&&|\|\|)[[:space:]]*'
wrapper='((timeout[[:space:]]+[^[:space:]]+|time|nice|nohup|command|env|[A-Za-z_]+=[^[:space:]]*)[[:space:]]+)*'
runner='((npx|pnpm|pnpm exec|pnpm dlx|npm exec|yarn)[[:space:]]+)?'
compiler='(([^[:space:]]*/)?(tsc|tsgo)|node[[:space:]]+[^[:space:]]*typescript[^[:space:]]*/bin/tsc)'
harmless='[[:space:]]+(--version|-v|--help|-h|--init)([[:space:]]|$)'

if grep -Eq "${start}${wrapper}${runner}${compiler}([[:space:]]|$)" <<<"$cmd" &&
  ! grep -Eq "${compiler}${harmless}" <<<"$cmd"; then
  echo "Refused: bare tsc/tsgo. A whole-repo program is 2-4GB and several agents at once swap this machine. Re-run the same command behind the machine-wide slots: ~/.local/bin/heavy-run-slot <command>. In a repo with a typecheck script, use that instead." >&2
  exit 2
fi
exit 0
