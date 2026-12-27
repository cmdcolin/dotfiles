#!/usr/bin/env python3
import json
import subprocess
import sys
import time
from pathlib import Path

HOOK = Path(__file__).parent / '.claude/hooks/refuse-sibling-worktree.sh'
TSC_HOOK = HOOK.with_name('refuse-bare-tsc.sh')
REPO = '/home/u/src/repo'
INSIDE = f'{REPO}/.claude/worktrees/foo'
ADD = 'git worktree add'

REFUSED = [
    (f'{ADD} ../x -b x', REPO),
    (f'{ADD} -q -b t /tmp/wt', REPO),
    (f'{ADD} --detach ~/src/wt HEAD', REPO),
    (f'{ADD} -f -- ../x', REPO),
    (f'{ADD} --reason why --lock ../x', REPO),
    (f'{ADD} .claude/worktrees', REPO),
    (f'git -C {REPO} worktree add ../x', '/'),
    (f'git -c a=b --no-pager worktree add ../x', REPO),
    (f'cd ~/src/repo && {ADD} ../x', '/'),
    (f'cd {REPO} 2>/dev/null && {ADD} ../x', INSIDE),
    (f'cd && {ADD} x', INSIDE),
    (f'cd "$(git rev-parse --git-common-dir)/.." && {ADD} ../x', INSIDE),
    (f'(cd {INSIDE} && ls); {ADD} x', REPO),
    (f'W=/tmp/wt; {ADD} $W/x', REPO),
    (f'W=/tmp/wt; for r in a b; do git -C $r worktree add -b t $W/$r HEAD; done', REPO),
    (f'for b in one two; do {ADD} ../$b; done', REPO),
    (f'{ADD} ../repo-$topic', REPO),
    (f'{ADD} "$(mktemp -d)" HEAD', INSIDE),
    (f'D=$(mktemp -d); {ADD} "$D/x"', INSIDE),
    (f'{ADD} "$TMPDIR/x"', INSIDE),
    (f'export W=../x; {ADD} "$W"', REPO),
    (f'{ADD} ${{W:-../x}}', REPO),
    (f'go() {{ {ADD} ../x; }}', REPO),
    (f'function go {{ {ADD} ../x; }}', REPO),
    (f'bash -c "{ADD} ../x"', REPO),
    (f'bash -euo pipefail -c "{ADD} ../x"', REPO),
    (f'eval "{ADD} ../x"', REPO),
    (f'timeout -k 5 30 {ADD} ../x', REPO),
    (f'FOO=1 nohup {ADD} ../x', REPO),
    (f'while ! {ADD} ../x; do sleep 1; done', REPO),
    (f'out="$({ADD} ../x 2>&1)"', REPO),
    (f'out=$({ADD} ../x 2>&1 | tail -1)', REPO),
    (f'`{ADD} ../x`', REPO),
    (f'{ADD} \\\n  ../x', REPO),
    (f"# don't clobber\n{ADD} ../x", REPO),
    (f"cd {REPO}  # user's checkout\n{ADD} ../x", REPO),
    (f'cat <<<EOF\n{ADD} ../x\nEOF', REPO),
    (f'x=$((1<<2))\n{ADD} ../x\n2', REPO),
    (f'cat <<EOF > a\nhi\nEOF\n{ADD} ../x', REPO),
]

ALLOWED = [
    (f'{ADD} .claude/worktrees/x -b x', REPO),
    (f'{ADD} --force 2>/dev/null .claude/worktrees/x', REPO),
    (f'{ADD} -b x -- .claude/worktrees/x', REPO),
    (f'git -C {REPO} worktree add .claude/worktrees/x', '/'),
    (f'cd {REPO} && {ADD} .claude/worktrees/x main', '/'),
    (f'cd .claude/worktrees 2>/dev/null && {ADD} x', REPO),
    (f'cd .claude/worktrees >/dev/null 2>&1; {ADD} x', REPO),
    (f'pushd .claude/worktrees > /dev/null; {ADD} x', REPO),
    (f'{ADD} ../bar', INSIDE),
    (f'W={REPO}/.claude/worktrees; {ADD} $W/x', REPO),
    (f'{ADD} $(git rev-parse --show-toplevel)/.claude/worktrees/x', REPO),
    (f'W=$(pwd)/.claude/worktrees/x; {ADD} "$W"', REPO),
    (f'export W=.claude/worktrees/x; {ADD} "$W"', REPO),
    (f'for d in .claude/worktrees/a .claude/worktrees/b; do {ADD} $d; done', REPO),
    (f'f() {{ {ADD} "$1"; }}', REPO),
    (f'W=${{W:-.claude/worktrees/x}}; {ADD} $W', REPO),
    (f'{ADD} "$WT"', REPO),
    (f'cd $R && {ADD} .claude/worktrees/x', REPO),
    ('git worktree list', REPO),
    ('git worktree remove ../x', REPO),
    (f'{ADD} --help', REPO),
    (f'git commit -m "never {ADD} ../x"', REPO),
    (f"git commit -m 'it; {ADD} ../x'", REPO),
    (f'grep -rn "{ADD}" .', REPO),
    (f'# note; {ADD} ../x\nls', REPO),
    (f'ls # or ({ADD} ../x)', REPO),
    (f"# don't\necho 'a; {ADD} ../x; b'\n# isn't", REPO),
    (f"cat > f <<'EOF'\n{ADD} ../x isn't ok\nEOF\necho done", REPO),
    (f"cat > f <<'END-MSG'\n{ADD} ../x\nEND-MSG", REPO),
    (f'cat > f <<\\EOF\n{ADD} ../x\nEOF', REPO),
    (f"cat > f <<'EOF.md'\n{ADD} ../x\nEOF.md", REPO),
    (f'cat <<A <<B\na\nA\n{ADD} ../x\nB', REPO),
    (f"cat <<'EOF'\n{ADD} ../x \\\nEOF\nls", REPO),
    (f'git commit -m "$(cat <<\'EOF\'\nit\'s {ADD} ../x\nEOF\n)"', REPO),
    (f'bash scripts/check.sh "{ADD} ../x"', REPO),
    (f'a=({ADD} ../x)', REPO),
    (f'find . -exec echo {{}} \\; {ADD} ../x', REPO),
    (f'python3 -c "print(\'{ADD} ../x\')"', REPO),
    (f'echo {ADD} ../x', REPO),
]

MALFORMED = [
    b'worktree add',
    b'["worktree add"]',
    b'"worktree add"',
    b'{"x": "worktree add"}',
    b'{"tool_input": null, "x": "worktree add"}',
    b'{"tool_input": {"command": ["git worktree add ../x"]}}',
    b'{"tool_input": {"command": "git worktree add ../x"}, "cwd": 5}',
    b'\xff worktree add',
    b'',
]

SLOW = [
    'echo \'' + 'a << b;\n' * 12000 + f'{ADD} ../x\'',
    'echo \'' + 'a << b;\n' * 5000 + f'{ADD} ../x\'',
    'echo \'' + 'x' * 48000 + f' {ADD} ../x',
    '"' * 20000 + f'{ADD} .claude/worktrees/x',
    "'$(" * 8000 + f' {ADD} .claude/worktrees/x',
]


TSC_REFUSED = [
    'tsc',
    'npx tsc --noEmit',
    'cd x && pnpm exec tsgo -b',
    'NODE_ENV=x timeout 90 tsc -p .',
    'node node_modules/typescript/bin/tsc',
]
TSC_ALLOWED = [
    'tsc --version',
    'pnpm typecheck',
    '~/.local/bin/heavy-run-slot npx tsc --noEmit',
    'ls tsc',
    'echo ok',
]


def status(data, hook=HOOK):
    return subprocess.run([hook], input=data, capture_output=True).returncode


def payload(command, cwd):
    return json.dumps({'tool_input': {'command': command}, 'cwd': cwd}).encode()


failures = []
for cases, expected in ((REFUSED, 2), (ALLOWED, 0)):
    for command, cwd in cases:
        got = status(payload(command, cwd))
        if got != expected:
            failures.append(f'expected {expected}, got {got}: {command!r} in {cwd}')
for commands, expected in ((TSC_REFUSED, 2), (TSC_ALLOWED, 0)):
    for command in commands:
        got = status(payload(command, REPO), TSC_HOOK)
        if got != expected:
            failures.append(f'expected {expected}, got {got}: {command!r}')
for data in MALFORMED:
    if status(data) != 0:
        failures.append(f'malformed input not allowed: {data!r}')
for command in SLOW:
    start = time.monotonic()
    status(payload(command, REPO))
    elapsed = time.monotonic() - start
    if elapsed > 1:
        failures.append(f'{elapsed:.1f}s on {len(command)} characters: {command[:30]!r}')

cases = REFUSED, ALLOWED, MALFORMED, SLOW, TSC_REFUSED, TSC_ALLOWED
print('\n'.join(failures) or f'{sum(map(len, cases))} passed')
sys.exit(bool(failures))
