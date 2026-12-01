#!/usr/bin/env bash
# Push settings.base.json into every ~/.claude* profile and point each at the
# shared statusline build.
#
# The profiles exist to run several Claude sessions side by side, so anything
# that is a preference rather than a per-profile fact should be identical in
# all of them. They drift instead: a setting gets changed in whichever profile
# is in front of you, the others keep the old value, and the difference is
# invisible until one behaves oddly.
#
# Merge rule: the base file is authoritative for the keys it defines, and keys
# it does not mention are left alone. That keeps genuinely per-profile settings
# -- effortLevel, credentials, survey state -- without having to list them.
# statusLine is written here rather than in the base file because the command
# depends on whether the Rust build succeeded.
#
# Re-runnable. Pass --dry-run to see the diff without writing.
set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BASE="$DIR/settings.base.json"
DRY=""
[ "${1:-}" = "--dry-run" ] && DRY=1

if [ -n "$DRY" ]; then
  cmd="$HOME/.local/bin/statusline"
  [ -x "$cmd" ] || cmd="node $HOME/.local/share/statusline/statusline.cjs"
else
  cmd=$("$DIR/../statusline/install.sh")
  echo "statusline installed: $cmd"
fi

for cfg in "$HOME"/.claude "$HOME"/.claude[0-9]; do
  [ -d "$cfg" ] || continue
  settings="$cfg/settings.json"

  echo "=== $cfg ==="
  # Per-profile copies from before the statusline moved to ~/.local.
  [ -n "$DRY" ] || rm -f "$cfg/bin/statusline" "$cfg/statusline.cjs" "$cfg/refresh.sh"

  BASE="$BASE" CMD="$cmd" SETTINGS="$settings" DRY="$DRY" python3 - <<'PY' || echo "  failed, $settings left as it was"
import json, os, shutil, sys

base = json.load(open(os.environ["BASE"]))
path = os.environ["SETTINGS"]
fresh = not os.path.exists(path)
cur = {} if fresh else json.load(open(path))
new = dict(cur)
if fresh:
    base = {"hooks": base["hooks"]}


def wirings(entry):
    return {(entry.get("matcher"), h.get("command")) for h in entry.get("hooks") or []}


# The base wins for what it defines; enabledPlugins merges key by key so a
# plugin enabled in one profile only is still turned off, not dropped. Hooks are
# added to whatever a profile already has.
for k, v in base.items():
    if k == "enabledPlugins":
        merged = dict(cur.get(k) or {})
        merged.update(v)
        new[k] = merged
    elif k == "hooks":
        merged = dict(cur.get(k) or {})
        for event, entries in v.items():
            existing = merged.get(event) or []
            installed = {wiring for e in existing for wiring in wirings(e)}
            merged[event] = existing + [e for e in entries if not wirings(e) & installed]
        new[k] = merged
    else:
        new[k] = v

if not fresh:
    new["statusLine"] = {
        "type": "command",
        "command": os.environ["CMD"],
        "refreshInterval": 30,
    }

changes = [k for k in sorted(set(cur) | set(new)) if cur.get(k) != new.get(k)]
if not changes:
    print("  already in sync")
    sys.exit(0)

for k in changes:
    print(f"  {k}: {json.dumps(cur.get(k))} -> {json.dumps(new.get(k))}")

if os.environ["DRY"]:
    print("  (dry run, not written)")
    sys.exit(0)

if not fresh:
    shutil.copy2(path, path + ".bak")
with open(path, "w") as f:
    json.dump(new, f, indent=2)
    f.write("\n")
print("  written" if fresh else f"  written (backup at {os.path.basename(path)}.bak)")
PY
done

echo
echo "Note: a running Claude session may rewrite its own settings.json on exit."
echo "Re-run this afterwards if a profile drifts back."
