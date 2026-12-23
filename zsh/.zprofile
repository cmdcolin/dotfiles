export LANG="${LANG:-en_US.UTF-8}"
export PAGER="${PAGER:-less}"
export LESS="${LESS:--g -i -M -R -S -w -X -z-4}"

typeset -gU path
path=("$HOME/.local/bin" $HOME/{,s}bin(N) /opt/{homebrew,local}/{,s}bin(N) /usr/local/{,s}bin(N) $path)

if [[ -z "$LESSOPEN" ]] && (( $#commands[(i)lesspipe(|.sh)] )); then
  export LESSOPEN="| /usr/bin/env $commands[(i)lesspipe(|.sh)] %s 2>&-"
fi
