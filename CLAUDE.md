# Dotfiles

`./link.sh` mirrors every dotfile under each top-level dir into `$HOME` at the
same relative path (`claude/.claude/CLAUDE.md` becomes `~/.claude/CLAUDE.md`), so
an edit here is live at once. `./install.sh [labserver]` sets up a machine and
runs it. Per-machine settings go in `~/.zshrc.local`,
`~/.zshenv.local` (PATH for non-interactive shells) and `~/.gitconfig.local`.

- **Branch on OS in `.tmux.conf` with `if-shell 'uname -s | grep -q Darwin'`**,
  never `%if "#{==:#(uname -s),Darwin}"`: `#()` is empty during config parsing,
  so that form takes the else branch.
- **`git/.gitconfig` must parse under ada's git 2.34**: git dies reading a
  value it does not know, and a later `~/.gitconfig.local` cannot override it.
  Put a newer-git value (`zdiff3`) in the local file instead.
- `statusline/` is built, so `link.sh` skips it: `claude/sync-profiles.sh`
  builds it into `~/.local/bin` and points every `~/.claude*` profile's
  settings.json at it.
- Labserver is a shared machine: add nothing to `.zshrc` that needs an
  apt/brew/cargo install, xclip or a display.
- **Commit with an explicit pathspec (`git commit -- <paths>`), `--amend`
  included.** Other agents share this index, and a bare commit includes whatever
  they have staged.
- Format shell scripts with
  `find . -path ./statusline/target -prune -o -name "*.sh" -print | xargs shfmt -w -i 2`.
  Format the zsh files by hand, since shfmt rejects zsh syntax.
