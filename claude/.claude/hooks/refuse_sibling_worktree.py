"""Exit 42 when a Bash command runs `git worktree add` on a path that resolves
outside a .claude/worktrees folder. Anything it cannot resolve is allowed."""

import json
import os
import re
import sys

REFUSED = 42
MAX_LENGTH = 50_000
UNKNOWN = '\0'

KEYWORDS = {'{', '}', '!', 'if', 'then', 'do', 'else', 'elif', 'while', 'until'}
WRAPPERS = {'command', 'env', 'exec', 'nice', 'nohup', 'sudo', 'time', 'timeout'}
WRAPPER_OPTIONS_WITH_VALUE = {'-u', '-n', '-k', '-s'}
DECLARATIONS = {'export', 'local', 'declare', 'readonly', 'typeset'}
SHELLS = {'bash', 'sh', 'zsh'}
GIT_OPTIONS_WITH_VALUE = {'-C', '-c', '--git-dir', '--work-tree', '--namespace'}
ADD_OPTIONS_WITH_VALUE = {'-b', '-B', '--reason'}

QUOTED = r"""\\.|\$'(?:\\.|[^'\\])*'|'[^']*'|"(?:\\.|[^"\\])*\""""
SUBSTITUTION = r"""\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`|\$\{[^}]*\}"""
WORD = rf"""(?:{QUOTED}|{SUBSTITUTION}|[^\s;&|()<>'"`\\])+"""
TOKEN = re.compile(
    rf"""(?P<array>\w+\+?=\([^()]*\))
    |(?P<redirect>(?:&>>?|\d*[<>]{{1,3}}[&|]?)[ \t]*(?:{WORD})?)
    |(?P<word>{WORD})
    |(?P<separator>[;&|()\n])
    |(?P<skip>.)""",
    re.S | re.X,
)
COMMENT = re.compile(rf"{QUOTED}|(?<![^\s;&|()])#[^\n]*", re.S)
HEREDOC = re.compile(
    r"""(?<!<)<<(?!<)-?[ \t]*(?:'([^'\n]+)'|"([^"\n]+)"|\\?([A-Za-z_][\w.-]*))"""
)
ASSIGNMENT = re.compile(r'([A-Za-z_]\w*)\+?=(.*)$', re.S)
PIECE = re.compile(
    r"""(?P<escape>\\.)
    |(?P<ansi>\$'(?:\\.|[^'\\])*')
    |(?P<single>'[^']*')
    |(?P<double>"(?:\\.|[^"\\])*")
    |(?P<command>\$\((?:[^()]|\([^()]*\))*\)|`[^`]*`)
    |(?P<default>\$\{(?P<default_name>\w+):?-(?P<default_value>[^}]*)\})
    |(?P<variable>\$\{?(?P<name>[A-Za-z_]\w*)\}?)
    |(?P<opaque>\$\{[^}]*\}|\$[\w@*?#!$-])
    |(?P<text>.)""",
    re.S | re.X,
)


def without_heredocs(text):
    kept = []
    lines = text.split('\n')
    stripped = {line.strip() for line in lines}
    pending = []
    for line in lines:
        if pending:
            if line.strip() == pending[0]:
                pending.pop(0)
        else:
            kept.append(line)
            delimiters = [a or b or c for a, b, c in HEREDOC.findall(line)]
            pending = [d for d in delimiters if d in stripped]
    return '\n'.join(kept)


def without_comments(text):
    return COMMENT.sub(lambda m: '' if m[0].startswith('#') else m[0], text)


def substitute(command, cwd):
    body = command[2:-1] if command.startswith('$') else command[1:-1]
    words = body.split()
    if words[:1] == ['pwd']:
        return cwd
    if words[:1] == ['mktemp']:
        return '/tmp/mktemp'
    return UNKNOWN


def value(word, variables, cwd):
    out = []
    for m in PIECE.finditer(word):
        kind = m.lastgroup
        kind = 'default' if m['default'] else 'variable' if m['variable'] else kind
        text = m[0]
        if kind == 'escape':
            out.append(text[1])
        elif kind == 'ansi':
            out.append(text[2:-1])
        elif kind == 'single':
            out.append(text[1:-1])
        elif kind == 'double':
            out.append(value(text[1:-1], variables, cwd))
        elif kind == 'command':
            out.append(substitute(text, cwd))
        elif kind == 'default':
            fallback = value(m['default_value'], variables, cwd)
            out.append(variables.get(m['default_name']) or fallback)
        elif kind == 'variable':
            out.append(variables.get(m['name'], UNKNOWN))
        elif kind == 'opaque':
            out.append(UNKNOWN)
        else:
            out.append(text)
    expanded = ''.join(out)
    tilde = word == '~' or word.startswith('~/')
    return variables['HOME'] + expanded[1:] if tilde else expanded


def join(base, path):
    return path if path.startswith(UNKNOWN) else os.path.join(base, path)


def inner_commands(word):
    unquoted = re.sub(r"'[^']*'", '', word)
    for m in re.finditer(r'\$\(((?:[^()]|\([^()]*\))*)\)|`([^`]*)`', unquoted):
        yield m[1] or m[2] or ''


def added_path(args):
    skip = False
    for i, arg in enumerate(args):
        if skip:
            skip = False
        elif arg in ADD_OPTIONS_WITH_VALUE:
            skip = True
        elif arg == '--':
            return args[i + 1] if i + 1 < len(args) else None
        elif not arg.startswith('-'):
            return arg
    return None


def worktree_add(words):
    directories = []
    i = 1
    while i < len(words) and words[i].startswith('-'):
        if words[i] == '-C' and i + 1 < len(words):
            directories.append(words[i + 1])
        i += 2 if words[i] in GIT_OPTIONS_WITH_VALUE else 1
    is_add = words[i : i + 2] == ['worktree', 'add']
    path = added_path(words[i + 2 :]) if is_add else None
    return (directories, path) if path else None


def outside(base, path):
    if path.startswith(UNKNOWN):
        return False
    if base.startswith(UNKNOWN) and not os.path.isabs(path):
        return path.startswith('../')
    resolved = os.path.normpath(os.path.join(base, path)).replace(UNKNOWN, 'unknown')
    return not re.search(r'/\.claude/worktrees/[^/]', resolved)


class Scope:
    def __init__(self, cwd, variables):
        self.cwd = cwd
        self.variables = variables

    def copy(self):
        return Scope(self.cwd, dict(self.variables))


def unwrap(raw, scope):
    words = list(raw)
    while words:
        assignment = ASSIGNMENT.match(words[0])
        if words[0] in KEYWORDS or words[0] in DECLARATIONS:
            words.pop(0)
        elif words[0] == 'function':
            words = words[2:]
        elif words[0] in WRAPPERS:
            words.pop(0)
            while words and (
                words[0].startswith('-') or re.match(r'[\d.]+[smhd]?$', words[0])
            ):
                option = words.pop(0)
                if option in WRAPPER_OPTIONS_WITH_VALUE and words:
                    words.pop(0)
        elif assignment:
            scope.variables[assignment[1]] = value(assignment[2], scope.variables, scope.cwd)
            words.pop(0)
        else:
            break
    return words


def shell_script(words):
    i = 1
    while i < len(words) and words[i].startswith('-'):
        if re.match(r'-[a-zA-Z]*c$', words[i]):
            return words[i + 1] if i + 1 < len(words) else None
        i += 2 if re.match(r'-[a-zA-Z]*[oO]$', words[i]) else 1
    return None


def check_command(raw, scope):
    for word in raw:
        for inner in inner_commands(word):
            yield from refused_paths(inner, scope.copy())
    raw = unwrap(raw, scope)
    words = [value(w, scope.variables, scope.cwd) for w in raw]
    name = os.path.basename(words[0]) if words else ''
    if name in {'cd', 'pushd'}:
        target = next((w for w in words[1:] if not re.match(r'-[A-Za-z]+$|--$', w)), None)
        if target == '-':
            scope.cwd = UNKNOWN
        elif target is None:
            scope.cwd = scope.variables['HOME']
        else:
            scope.cwd = join(scope.cwd, target)
    elif name == 'for' and words[2:3] == ['in'] and len(words) > 3:
        scope.variables[words[1]] = words[3]
    elif name in SHELLS:
        script = shell_script(words)
        if script:
            yield from refused_paths(script, scope.copy())
    elif name == 'eval':
        yield from refused_paths(' '.join(words[1:]), scope.copy())
    elif name == 'git':
        found = worktree_add(words)
        if found:
            directories, path = found
            base = scope.cwd
            for directory in directories:
                base = join(base, directory)
            if outside(base, path):
                yield path.replace(UNKNOWN, '…')


def refused_paths(text, scope):
    cleaned = without_comments(without_heredocs(text).replace('\\\n', ' '))
    scopes = []
    words = []
    for m in TOKEN.finditer(cleaned + '\n'):
        if m['word']:
            words.append(m['word'])
        elif m['separator']:
            yield from check_command(words, scope)
            words = []
            if m[0] == '(':
                scopes.append(scope)
                scope = scope.copy()
            elif m[0] == ')' and scopes:
                scope = scopes.pop()


def main():
    payload = json.loads(sys.stdin.buffer.read())
    command = payload['tool_input']['command']
    if len(command) <= MAX_LENGTH and re.search(r'worktree[\s\\]+add\b', command):
        home = os.path.expanduser('~')
        variables = {'HOME': home, 'TMPDIR': os.environ.get('TMPDIR') or '/tmp'}
        scope = Scope(payload.get('cwd') or UNKNOWN, variables)
        refused = next(refused_paths(command, scope), None)
        if refused:
            print(
                f'Refused: git worktree add {refused}. Worktrees go inside the repo '
                'they belong to, never beside its checkout or in a scratch folder: '
                '`git -C <repo> worktree add .claude/worktrees/<name> -b <branch>`.',
                file=sys.stderr,
            )
            return REFUSED
    return 0


try:
    status = main()
except Exception:
    status = 0
sys.exit(status)
