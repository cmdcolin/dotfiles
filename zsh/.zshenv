# Ubuntu's /etc/zsh/zshrc runs its own compinit before ~/.zshrc; base.zsh runs
# the only one we need.
skip_global_compinit=1

# A non-login, non-interactive shell still needs the login environment.
if [[ $SHLVL -eq 1 && ! -o LOGIN && -s "${ZDOTDIR:-$HOME}/.zprofile" ]]; then
  source "${ZDOTDIR:-$HOME}/.zprofile"
fi

[[ -f "$HOME/.cargo/env" ]] && source "$HOME/.cargo/env"

# PATH entries that non-interactive shells (ssh host cmd, agents) need too.
[[ -f "$HOME/.zshenv.local" ]] && source "$HOME/.zshenv.local"
