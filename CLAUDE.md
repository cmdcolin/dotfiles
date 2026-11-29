# Dotfiles

## Structure

- `zsh/.zshrc` — shell config; OS-specific bits live inside `if [[ "$OSTYPE" == "linux-gnu"* ]]` / `darwin` blocks
- `zsh/.zpreztorc` — zprezto config
- `bin/.local/bin/` — standalone zsh scripts (`upall`, `cleanup`) kept out of `.zshrc`
- `tmux/.tmux.conf` — tmux config; branch on OS with `if-shell 'uname -s | grep -q Darwin'`, never `%if "#{==:#(uname -s),Darwin}"` — `#()` evaluates to empty during config parsing, so that form silently takes the else branch
- `statusline/` — Claude Code statusline (Rust, with a Node fallback). Built rather than symlinked, so `link.sh` skips it; `install.sh` runs it via `claude/sync-profiles.sh`, which builds it once into `~/.local/bin` and points every `~/.claude*` profile's settings.json at it. See its README.

Labserver is a shared machine — avoid apt/brew/cargo installs and anything requiring xclip or a display when adding to `.zshrc`.

## Deploying Configs (Symlinking)

To "activate" these dotfiles, use `link.sh`. This creates symbolic links from this repository to your home directory (`$HOME`), allowing you to edit files here and have the changes take effect immediately.

```sh
./link.sh
```

Every file under each top-level dir is mirrored into `$HOME` at the same
relative path — so `zsh/.zshrc` becomes `~/.zshrc` and
`claude/.claude/CLAUDE.md` becomes `~/.claude/CLAUDE.md`.

- **Idempotent**: Safe to run multiple times. Takes no arguments — there are no
  per-host config variants.
- **Backups**: Existing real files in `$HOME` are moved to `.bak` first.
- **Cleanup**: Dangling `$HOME` symlinks pointing into this repo are removed.
- Per-machine settings that shouldn't be committed go in `~/.zshrc.local` and
  `~/.gitconfig.local`, which `.zshrc` and `.gitconfig` load last if present
  (e.g. `gpgsign = false` on a server without the signing key).

## Installation

```sh
./install.sh [labserver]
```

- Installs basic dev tools (brew, apt, cargo, pnpm, uv, etc.)
- Sets up Zsh Prezto
- Runs `link.sh` automatically

## Git

Strongly prefer committing with an explicit pathspec (`git commit -- <paths>`)
over `git add` plus a bare `git commit`. Another agent may be working in the same
worktree, and the git index is shared, so a bare commit silently sweeps up
whatever they have staged (and theirs sweeps up yours).

This applies to `--amend` too, where it's worse: the stray files land in a commit
that already exists rather than a new one, so the mistake is behind you before
it's visible.

## Formatting

```sh
find . -path ./statusline/target -prune -o -name "*.sh" -print | xargs shfmt -w -i 2
```

shfmt only parses bash, so the zsh files (`.zshrc`, `.zpreztorc`) are formatted
by hand — `.zshrc` uses zsh-only syntax such as glob qualifiers (`*(N)`) that
shfmt rejects outright.
