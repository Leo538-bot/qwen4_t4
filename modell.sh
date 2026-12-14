#!/bin/bash
# Linux, Bash 4+, Docker Compose v2. No model database or Python on the host.
set -euo pipefail
origin=$PWD
cd -- "$(dirname -- "$0")"
die() { echo "Fehler: $*" >&2; exit 1; }
[[ ! -L models ]] || die 'models darf kein symbolischer Link sein.'
mkdir -p models
# Explicit -f disables automatic override discovery.
dc() {
  local files=(-f compose.yaml)
  if [[ -f compose.override.yaml ]]; then files+=(-f compose.override.yaml); fi
  docker compose "${files[@]}" "$@"
}

check_name() {
  local name=$1
  [[ $name != */* && $name != .* && $name != *[[:cntrl:]]* && ${name,,} == *.gguf ]] ||
    die 'Eine einzelne .gguf-Datei ohne Pfad angeben.'
  [[ ${name,,} != mmproj* && ! ${name,,} =~ -[0-9]{5}-of-[0-9]{5}\.gguf$ ]] ||
    die 'Nur eigenständige GGUF-Textmodelle, keine Projektoren oder Teilstücke.'
}
check_file() {
  [[ -f $1 && ! -L $1 && -r $1 ]] || die 'Datei fehlt, ist ein Link oder ist nicht lesbar.'
  [[ $(head -c 4 -- "$1") == GGUF ]] || die 'Kein GGUF-Header. Download prüfen.'
}
items=()
list() {
  local path name
  items=()
  echo '  0) Qwen4 (Standardprofil)'
  for path in models/*.[gG][gG][uU][fF]; do
    [[ -f $path && ! -L $path ]] || continue
    name=${path#models/}
    [[ $name != *[[:cntrl:]]* ]] || continue
    items+=("$name")
    printf '%3d) %s\n' "${#items[@]}" "$name"
  done
  if (( ${#items[@]} == 0 )); then echo 'Keine eigenen Modelle. Eine .gguf-Datei in models/ ablegen.'; fi
}
pick() {
  local number=$1
  if [[ ! $number =~ ^[1-9][0-9]{0,5}$ ]] || (( number > ${#items[@]} )); then
    die 'Ungültige Modellnummer.'
  fi
  file=${items[number-1]}
}
add() {
  local src=$1 name=${1##*/}
  [[ $src == /* ]] || src=$origin/$src
  check_name "$name"
  check_file "$src"
  [[ ! -e models/$name && ! -L models/$name ]] || die 'Datei bereits vorhanden, nichts überschrieben.'
  tmp=$(mktemp models/.import.XXXXXXXX)
  trap 'rm -f -- "$tmp"' EXIT
  cp --reflink=auto -- "$src" "$tmp"
  chmod 0644 "$tmp"
  mv -nT -- "$tmp" "models/$name"
  [[ ! -e $tmp ]] || die 'Zieldatei bereits vorhanden.'
  trap - EXIT
  printf 'Hinzugefügt: %s (Original bleibt erhalten)\n' "$name"
}
remove() {
  local file=$1 ids id used answer
  [[ $file != */* && $file != .* && ${file,,} == *.gguf && $file != *[[:cntrl:]]* ]] ||
    die 'Nur lokale GGUF-Dateien entfernen.'
  [[ -f models/$file && ! -L models/$file ]] || die 'Keine reguläre Modelldatei.'
  ids=$(dc ps -aq qwen4) || die 'Containerstatus nicht prüfbar. Nichts gelöscht.'
  for id in $ids; do
    used=$(docker inspect --format '{{index .Config.Labels "t4.local.filename"}}' "$id") ||
      die 'Containerstatus nicht prüfbar. Nichts gelöscht.'
    [[ $used != "$file" ]] || die 'Noch ausgewählt. Erst wechseln oder mit bash modell.sh stop den Container entfernen.'
  done
  printf 'models/%s endgültig löschen? Zum Bestätigen JA eingeben: ' "$file"
  read -r answer || return 0
  if [[ $answer == JA ]]; then
    rm -- "models/$file"
    echo 'Lokale Datei entfernt.'
  else
    echo 'Nichts gelöscht.'
  fi
}
start() {
  local mode=$1
  local opts=()
  if [[ $mode != qwen4 ]]; then
    check_name "$mode"
    check_file "models/$mode"
    export LOCAL_FILE=$mode
    opts=(-f compose.local.yaml)
  fi
  dc "${opts[@]}" up -d --no-build --pull never qwen4
  echo 'Start angefordert. Logs: docker compose logs -f qwen4'
}
stop_model() { dc rm -s -f qwen4; }
case ${1:-menu} in
  liste|list) list ;;
  add) add "${2:?Pfad zur GGUF-Datei fehlt}" ;;
  remove) remove "${2:?Dateiname fehlt}" ;;
  start) start "${2:?Dateiname fehlt}" ;;
  qwen4) start qwen4 ;;
  stop) stop_model ;;
  menu)
    list
    echo 'Nummer = starten | + = hinzufügen | - = löschen | s = stoppen | x = beenden'
    read -r -p 'Auswahl: ' choice
    case $choice in
      0) start qwen4 ;;
      +) read -r -p 'Pfad zur GGUF-Datei (ohne Anführungszeichen): ' path; add "$path" ;;
      -) read -r -p 'Nummer des eigenen Modells: ' num; pick "$num"; remove "$file" ;;
      s) stop_model ;;
      x|'') exit 0 ;;
      *) pick "$choice"; start "$file" ;;
    esac ;;
  *) die 'bash modell.sh [liste | add PFAD | start DATEINAME | remove DATEINAME | qwen4 | stop]' ;;
esac
