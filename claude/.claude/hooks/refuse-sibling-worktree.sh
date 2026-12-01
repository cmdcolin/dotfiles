#!/usr/bin/env bash
input=$(cat)
if [[ $input == *worktree* ]] && command -v python3 >/dev/null; then
  python3 -I /dev/fd/3 3<<'PY' <<<"$input"
import json
import os
import re
import shlex
import sys

GIT_OPTIONS_WITH_VALUE = {'-C', '-c', '--git-dir', '--work-tree', '--namespace'}
ADD_OPTIONS_WITH_VALUE = {'-b', '-B', '--reason'}
SHELLS = {'bash', 'sh', 'zsh'}
SEPARATOR = re.compile(r'[;&|()\n]+$')
HEREDOC = re.compile(r"<<-?[ \t]*(['\"]?)(\w+)\1([^\n]*)\n.*?^[ \t]*\2[ \t]*$", re.S | re.M)
ASSIGNMENT = re.compile(r'([A-Za-z_]\w*)=(.*)$', re.S)


def simple_commands(text):
    lexer = shlex.shlex(
        HEREDOC.sub(r'\3', text.replace('\\\n', ' ')),
        posix=True,
        punctuation_chars=';&|()\n',
    )
    lexer.whitespace = ' \t\r'
    lexer.whitespace_split = True
    lexer.commenters = ''
    words = []
    for word in lexer:
        if SEPARATOR.match(word):
            yield words
            words = []
        else:
            words.append(word)
    yield words


def expand(word, variables):
    return re.sub(
        r'\$\{?([A-Za-z_]\w*)\}?',
        lambda m: variables.get(m[1], m[0]),
        re.sub(r'^~(?=/|$)', variables['HOME'], word),
    )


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
    if words[:1] != ['git'] and not (words and words[0].endswith('/git')):
        return None
    directories = []
    i = 1
    while i < len(words) and words[i].startswith('-'):
        if words[i] == '-C' and i + 1 < len(words):
            directories.append(words[i + 1])
        i += 2 if words[i] in GIT_OPTIONS_WITH_VALUE else 1
    if words[i : i + 2] == ['worktree', 'add']:
        path = added_path(words[i + 2 :])
        return (directories, path) if path else None
    return None


def allowed(path):
    return re.search(r'/\.claude/worktrees/[^/]', os.path.normpath(path))


def refused_paths(text, cwd, variables):
    for words in simple_commands(text):
        while words and (
            words[0] in {'{', 'if', 'then', 'do', 'else', '!', 'env', 'command', 'nohup', 'time', 'timeout'}
            or re.match(r'\d+[smh]?$', words[0])
            or ASSIGNMENT.match(words[0])
        ):
            assignment = ASSIGNMENT.match(words[0])
            if assignment:
                variables[assignment[1]] = expand(assignment[2], variables)
            words = words[1:]
        if words and words[0] in {'cd', 'pushd'} and len(words) > 1:
            cwd = os.path.join(cwd, expand(words[-1], variables))
        elif len(words) > 2 and os.path.basename(words[0]) in SHELLS and 'c' in words[1].lstrip('-'):
            yield from refused_paths(words[2], cwd, dict(variables))
        else:
            found = worktree_add(words)
            if found:
                directories, path = found
                base = cwd
                for directory in directories:
                    base = os.path.join(base, expand(directory, variables))
                resolved = os.path.join(base, expand(path, variables))
                if not allowed(resolved):
                    yield path


payload = json.load(sys.stdin)
command = payload.get('tool_input', {}).get('command') or ''
try:
    refused = list(
        refused_paths(command, payload.get('cwd') or os.getcwd(), {'HOME': os.path.expanduser('~')})
    )
except ValueError:
    refused = []
if refused:
    print(
        f'Refused: git worktree add {refused[0]}. Worktrees go inside the repo they '
        'belong to, never beside its checkout or in a scratch folder: '
        '`git -C <repo> worktree add .claude/worktrees/<name> -b <branch>`.',
        file=sys.stderr,
    )
    sys.exit(2)
PY
  exit $?
fi
exit 0
