# Replaces the prezto framework: options, completion, keys, aliases, prompt.
# The plugins are still read from the ~/.zprezto checkout.

() {
local ext="$HOME/.zprezto/modules"

# --- Options -----------------------------------------------------------------
setopt COMBINING_CHARS INTERACTIVE_COMMENTS RC_QUOTES CORRECT
setopt LONG_LIST_JOBS AUTO_RESUME NOTIFY
unsetopt BG_NICE HUP CHECK_JOBS MAIL_WARNING
setopt AUTO_CD AUTO_PUSHD PUSHD_IGNORE_DUPS PUSHD_SILENT PUSHD_TO_HOME CDABLE_VARS
setopt EXTENDED_GLOB
unsetopt CLOBBER CASE_GLOB FLOW_CONTROL

HISTFILE="$HOME/.zsh_history"
HISTSIZE=100000
SAVEHIST=100000
setopt EXTENDED_HISTORY SHARE_HISTORY HIST_VERIFY HIST_IGNORE_SPACE
setopt HIST_EXPIRE_DUPS_FIRST HIST_IGNORE_DUPS HIST_IGNORE_ALL_DUPS
setopt HIST_FIND_NO_DUPS HIST_SAVE_NO_DUPS

WORDCHARS='*?_-.[]~&;!#$%^(){}<>'

export LESS_TERMCAP_mb=$'\e[01;31m' LESS_TERMCAP_md=$'\e[01;31m'
export LESS_TERMCAP_me=$'\e[0m' LESS_TERMCAP_se=$'\e[0m' LESS_TERMCAP_ue=$'\e[0m'
export LESS_TERMCAP_so=$'\e[00;47;30m' LESS_TERMCAP_us=$'\e[01;32m'

# --- Completion --------------------------------------------------------------
# Before compinit: with EDITOR=nvim zsh starts in vi mode, and compinit would add
# its bindings to that keymap instead.
bindkey -e
setopt COMPLETE_IN_WORD ALWAYS_TO_END PATH_DIRS AUTO_MENU AUTO_LIST AUTO_PARAM_SLASH
unsetopt MENU_COMPLETE
[[ -d $ext/completion/external/src ]] && fpath=($ext/completion/external/src $fpath)

# Scanning fpath is the slow part, so do it once a day and trust the dump (-C)
# otherwise. After installing a new completion: rm ~/.cache/zsh/zcompdump
local cache="${XDG_CACHE_HOME:-$HOME/.cache}/zsh"
local dump="$cache/zcompdump"
autoload -Uz compinit
if [[ -n $dump(#qNmh-20) ]]; then
  compinit -C -d "$dump"
else
  mkdir -p "$cache"
  compinit -i -d "$dump"
  touch "$dump"
  zcompile "$dump"
fi

export LS_COLORS="${LS_COLORS:-di=34:ln=35:so=32:pi=33:ex=31:bd=36;01:cd=33;01:su=31;40;07:sg=36;40;07:tw=32;40;07:ow=33;40;07:}"
zstyle ':completion:*:default' list-colors ${(s.:.)LS_COLORS}
zstyle ':completion:*:default' list-prompt '%S%M matches%s'
zstyle ':completion::complete:*' use-cache on
zstyle ':completion::complete:*' cache-path "$cache/zcompcache"
zstyle ':completion:*' matcher-list 'm:{[:lower:]}={[:upper:]}' 'm:{[:upper:]}={[:lower:]}' 'r:|[._-]=* r:|=*' 'l:|=* r:|=*'
zstyle ':completion:*:*:*:*:*' menu select
zstyle ':completion:*:matches' group yes
zstyle ':completion:*:options' description yes
zstyle ':completion:*:options' auto-description '%d'
zstyle ':completion:*:corrections' format ' %F{green}-- %d (errors: %e) --%f'
zstyle ':completion:*:descriptions' format ' %F{yellow}-- %d --%f'
zstyle ':completion:*:messages' format ' %F{purple} -- %d --%f'
zstyle ':completion:*:warnings' format ' %F{red}-- no matches found --%f'
zstyle ':completion:*' format ' %F{yellow}-- %d --%f'
zstyle ':completion:*' group-name ''
zstyle ':completion:*' verbose yes
zstyle ':completion:*' completer _complete _match _approximate
zstyle ':completion:*:match:*' original only
zstyle -e ':completion:*:approximate:*' max-errors 'reply=($((($#PREFIX+$#SUFFIX)/3>7?7:($#PREFIX+$#SUFFIX)/3))numeric)'
zstyle ':completion:*:functions' ignored-patterns '(_*|pre(cmd|exec))'
zstyle ':completion:*:*:-subscript-:*' tag-order indexes parameters
zstyle ':completion:*:*:cd:*' tag-order local-directories directory-stack path-directories
zstyle ':completion:*:-tilde-:*' group-order named-directories path-directories users expand
zstyle ':completion:*' squeeze-slashes true
zstyle ':completion:*:*:*:users' ignored-patterns '_*'
zstyle '*' single-ignored show
zstyle ':completion:*:(rm|kill|diff):*' ignore-line other
zstyle ':completion:*:rm:*' file-patterns '*:all-files'
zstyle ':completion:*:*:*:*:processes' command 'ps -u $LOGNAME -o pid,user,command -w'
zstyle ':completion:*:*:kill:*:processes' list-colors '=(#b) #([0-9]#) ([0-9a-z-]#)*=01;36=0=01'
zstyle ':completion:*:*:kill:*' force-list always
zstyle ':completion:*:*:kill:*' insert-ids single
zstyle ':completion:*:manuals' separate-sections true
zstyle ':completion:*:(ssh|scp|rsync):*' tag-order 'hosts:-host:host hosts:-domain:domain hosts:-ipaddr:ip\ address *'
zstyle ':completion:*:(ssh|scp|rsync):*:hosts-host' ignored-patterns '*(.|:)*' loopback ip6-loopback localhost ip6-localhost broadcasthost
zstyle ':completion:*:(ssh|scp|rsync):*:hosts-domain' ignored-patterns '<->.<->.<->.<->' '^[-[:alnum:]]##(.[-[:alnum:]]##)##' '*@*'
zstyle ':completion:*:(ssh|scp|rsync):*:hosts-ipaddr' ignored-patterns '^(<->.<->.<->.<->|(|::)([[:xdigit:].]##:(#c,2))##(|%*))' '127.0.0.<->' '255.255.255.255' '::1' 'fe80::*'

# --- Keys --------------------------------------------------------------------
autoload -Uz edit-command-line bracketed-paste-url-magic url-quote-magic
zle -N edit-command-line
zle -N bracketed-paste bracketed-paste-url-magic
zle -N self-insert url-quote-magic

[[ -r $ext/history-substring-search/external/zsh-history-substring-search.zsh ]] &&
  source $ext/history-substring-search/external/zsh-history-substring-search.zsh
HISTORY_SUBSTRING_SEARCH_GLOBBING_FLAGS=i
unset HISTORY_SUBSTRING_SEARCH_HIGHLIGHT_{FOUND,NOT_FOUND}

_base-prepend-sudo() { [[ $BUFFER == su(do|)\ * ]] || { BUFFER="sudo $BUFFER"; (( CURSOR += 5 )) } }
_base-pound-toggle() {
  if [[ $BUFFER == '#'* ]]; then
    (( CURSOR == $#BUFFER )) || (( CURSOR -= 1 ))
    BUFFER="${BUFFER:1}"
  else
    BUFFER="#$BUFFER"; (( CURSOR += 1 ))
  fi
}
_base-glob-alias() { zle _expand_alias; zle expand-word; zle magic-space }
zle -N _base-prepend-sudo
zle -N _base-pound-toggle
zle -N _base-glob-alias

# Arrows, Home and End come in two encodings depending on the terminal's mode.
local k
for k in '^[[A' '^[OA' '^P'; do bindkey $k history-substring-search-up; done
for k in '^[[B' '^[OB' '^N'; do bindkey $k history-substring-search-down; done
for k in '^[[H' '^[OH' '^[[1~'; do bindkey $k beginning-of-line; done
for k in '^[[F' '^[OF' '^[[4~'; do bindkey $k end-of-line; done
for k in '^[[1;5D' '^[[5D' '^[^[[D' '^[^[OD' '^[Od'; do bindkey $k emacs-backward-word; done
for k in '^[[1;5C' '^[[5C' '^[^[[C' '^[^[OC' '^[Oc'; do bindkey $k emacs-forward-word; done
for k in '^[K' '^[k'; do bindkey $k backward-kill-line; done
for k in '^[E' '^[e'; do bindkey $k expand-cmd-path; done
for k in '^[M' '^[m'; do bindkey $k copy-prev-shell-word; done
for k in '^Q' '^[Q' '^[q'; do bindkey $k push-line-or-edit; done
bindkey '^[[3~' delete-char
bindkey '^[[2~' overwrite-mode
bindkey '^[[Z' reverse-menu-complete
bindkey ' ' magic-space
for k in '^[B' '^[b'; do bindkey $k emacs-backward-word; done
for k in '^[F' '^[f'; do bindkey $k emacs-forward-word; done
bindkey '^[_' redo
bindkey '^[;' _base-pound-toggle
bindkey '^R' history-incremental-pattern-search-backward
bindkey '^S' history-incremental-pattern-search-forward
bindkey '^X^B' vi-find-prev-char
bindkey '^X^]' vi-match-bracket
bindkey '^X^E' edit-command-line
bindkey '^X^S' _base-prepend-sudo
bindkey '^@' _base-glob-alias

# --- Aliases -----------------------------------------------------------------
if [[ $OSTYPE == darwin* ]]; then
  alias ls='ls -G' o=open
else
  alias ls='ls --group-directories-first --color=auto' o=xdg-open
  if (( $+commands[xclip] )); then
    alias pbcopy='xclip -selection clipboard -in' pbpaste='xclip -selection clipboard -out'
  elif (( $+commands[xsel] )); then
    alias pbcopy='xsel --clipboard --input' pbpaste='xsel --clipboard --output'
  fi
fi
alias l='ls -1A' la='ll -A' lt='ll -tr' lk='ll -Sr'
alias cp='cp -i' mv='mv -i' rm='rm -i' ln='ln -i' mkdir='mkdir -p'
alias df='df -kh' du='du -kh' grep='grep --color=auto'
alias find='noglob find' rsync='noglob rsync' scp='noglob scp' history='noglob history'
alias -- -='cd -' d='dirs -v'
for k in {1..9}; do alias "$k=cd +$k"; done

# --- Prompt ------------------------------------------------------------------
# Looks like prezto's sorin theme. Git status runs in the background and
# redraws when it lands, so a big or busy repo never delays the prompt.
setopt PROMPT_SUBST
autoload -Uz add-zsh-hook
zmodload zsh/system
typeset -g _git_prompt='' _git_prompt_dir='' _git_prompt_fd='' _git_prompt_pid='' _pwd_prompt=''

_git_prompt_render() {
  emulate -L zsh
  setopt extended_glob
  local line branch oid xy gitdir action
  local -A n
  while IFS= read -r line; do
    case $line in
      '# branch.oid '*) oid=${line##* } ;;
      '# branch.head '*) branch=${line##* } ;;
      '# branch.ab '*)
        [[ $line == *' +0 '* ]] || n[ahead]=1
        [[ $line == *' -0' ]] || n[behind]=1 ;;
      [12]' '*)
        xy=${line[3,4]}
        [[ $xy == A* ]] && n[added]=1
        [[ $xy == *D* ]] && n[deleted]=1
        [[ $xy == *[MT]* ]] && n[modified]=1
        [[ $xy == *[RC]* ]] && n[renamed]=1 ;;
      'u '*) n[unmerged]=1 ;;
      '? '*) n[untracked]=1 ;;
    esac
  done < <(git status --porcelain=v2 --branch 2>/dev/null)
  [[ -n $branch ]] || return
  # Not --show-stash: ada's git 2.34 rejects it with porcelain v2.
  git rev-parse -q --verify refs/stash &>/dev/null && n[stashed]=1

  gitdir=$(git rev-parse --git-dir 2>/dev/null)
  if [[ -d $gitdir/rebase-merge || -d $gitdir/rebase-apply ]]; then action=rebase
  elif [[ -f $gitdir/MERGE_HEAD ]]; then action=merge
  elif [[ -f $gitdir/CHERRY_PICK_HEAD ]]; then action=cherry-pick
  elif [[ -f $gitdir/REVERT_HEAD ]]; then action=revert
  elif [[ -f $gitdir/BISECT_LOG ]]; then action=bisect
  fi

  local out
  if [[ $branch == '(detached)' ]]; then out=" %B%F{3}${oid[1,7]}%f%b"
  else out=" %B%F{2}${branch//\%/%%}%f%b"
  fi
  [[ -n $action ]] && out+="%F{7}:%f%B%F{9}$action%f%b"
  local spec
  for spec in ahead:13:⬆ behind:13:⬇ stashed:6:✭ added:2:✚ deleted:1:✖ \
    modified:4:✱ renamed:5:➜ unmerged:3:═ untracked:7:◼; do
    local f=(${(s.:.)spec})
    (( ${+n[$f[1]]} )) && out+=" %B%F{$f[2]}$f[3]%f%b"
  done
  print -rn -- "$out"
}

_git_prompt_cancel() {
  [[ -n $_git_prompt_fd ]] || return 0
  zle -F $_git_prompt_fd 2>/dev/null
  exec {_git_prompt_fd}<&-
  kill $_git_prompt_pid 2>/dev/null
  _git_prompt_fd=''
}

_git_prompt_ready() {
  local out
  IFS= read -r -d '' -u $1 out
  zle -F $1
  exec {1}<&-
  _git_prompt_fd=''
  [[ $out == $_git_prompt ]] && return
  _git_prompt=$out
  zle reset-prompt
}

_base_precmd() {
  emulate -L zsh
  setopt extended_glob
  # ~/src/dotfiles -> ~/s/dotfiles
  local p="${PWD/#$HOME/~}"
  if [[ $p != [/~] ]]; then
    p="${${${(@j:/:M)${(@s:/:)p}##.#?}:h}%/}/${p:t}"
  fi
  _pwd_prompt=${p//\%/%%}

  _git_prompt_cancel
  # Don't show the last directory's branch while the new one loads.
  [[ $PWD == $_git_prompt_dir ]] || _git_prompt=''
  _git_prompt_dir=$PWD
  exec {_git_prompt_fd}< <(_git_prompt_render)
  _git_prompt_pid=$sysparams[procsubstpid]
  zle -F $_git_prompt_fd _git_prompt_ready
}
add-zsh-hook precmd _base_precmd

PROMPT='${SSH_TTY:+"%F{9}%n%f%F{7}@%f%F{3}%m%f "}%F{4}${_pwd_prompt}%(!. %B%F{1}#%f%b.) %B%F{1}❯%F{3}❯%F{2}❯%f%b '
RPROMPT='%(?:: %F{1}✘ %? %f)${VIM:+" %B%F{6}V%f%b"}${_git_prompt}'
SPROMPT='zsh: correct %F{1}%R%f to %F{2}%r%f [nyae]? '

# --- Syntax highlighting: last, since it wraps the widgets above -------------
[[ -r $ext/syntax-highlighting/external/zsh-syntax-highlighting.zsh ]] &&
  source $ext/syntax-highlighting/external/zsh-syntax-highlighting.zsh
typeset -ga ZSH_HIGHLIGHT_HIGHLIGHTERS=(main)
}
