#!/usr/bin/env bash
# Open a Hunk review in a new terminal multiplexer tab and wait for its
# session. Prints "session=<id>" and "location=<where>" on success.
#
# Exit codes: 0 opened, 2 usage, 3 no supported multiplexer, 4 Hunk missing or
# too old, 5 the session did not appear.
set -euo pipefail

MIN_MAJOR=0
MIN_MINOR=24
WAIT_SECONDS=${HUNK_OPEN_WAIT_SECONDS:-20}

usage() {
  cat <<'USAGE'
Usage: hunk-open.sh [--cwd <dir>] [--label <text>] -- <hunk arguments...>

Examples:
  hunk-open.sh --cwd /path/to/repo -- diff main
  hunk-open.sh -- diff main @
USAGE
}

cwd=$PWD
label=hunk
while [ "$#" -gt 0 ]; do
  case "$1" in
    --cwd) [ "$#" -ge 2 ] || { usage >&2; exit 2; }; cwd=$2; shift 2 ;;
    --label) [ "$#" -ge 2 ] || { usage >&2; exit 2; }; label=$2; shift 2 ;;
    -h|--help) usage; exit 0 ;;
    --) shift; break ;;
    *) usage >&2; exit 2 ;;
  esac
done
[ "$#" -gt 0 ] || { usage >&2; exit 2; }
[ -d "$cwd" ] || { echo "hunk-open: not a directory: $cwd" >&2; exit 2; }
cwd=$(cd "$cwd" && pwd -P)

if ! command -v hunk >/dev/null 2>&1; then
  echo "hunk-open: hunk is not on PATH" >&2
  exit 4
fi
version=$(hunk --version 2>/dev/null | grep -oE '[0-9]+\.[0-9]+(\.[0-9]+)?' | head -n 1 || true)
major=${version%%.*}
rest=${version#*.}
minor=${rest%%.*}
if [ -z "$version" ] || [ "$major" -lt "$MIN_MAJOR" ] ||
  { [ "$major" -eq "$MIN_MAJOR" ] && [ "$minor" -lt "$MIN_MINOR" ]; }; then
  echo "hunk-open: Hunk ${version:-unknown} is older than $MIN_MAJOR.$MIN_MINOR" >&2
  exit 4
fi

hc_space=
if [ -n "${HC_TERMINAL_ID:-}" ] && command -v hc >/dev/null 2>&1; then
  hc_space=$(hc get --json "$HC_TERMINAL_ID" 2>/dev/null |
    { grep -oE '"herdr\.space": *"[^"]+"' || true; } | head -n 1 | cut -d'"' -f4)
fi
if [ -n "$hc_space" ]; then
  mux=hc
elif [ "${HERDR_ENV:-}" = 1 ] && command -v herdr >/dev/null 2>&1; then
  mux=herdr
elif [ -n "${TMUX:-}" ] && command -v tmux >/dev/null 2>&1; then
  mux=tmux
else
  echo "hunk-open: not inside the Herdr app, Herdr, or tmux" >&2
  exit 3
fi

session_ids() {
  { hunk session list --json 2>/dev/null || true; } |
    { grep -oE '"sessionId": *"[^"]+"' || true; } | cut -d'"' -f4 | sort
}

command_line=hunk
for arg in "$@"; do
  command_line+=" $(printf '%q' "$arg")"
done

before=$(session_ids)

case "$mux" in
  hc)
    # The Herdr app shows a herdr-core terminal with these labels as a new tab.
    tab=tb$(od -An -N16 -tx1 /dev/urandom | tr -d ' \n')
    created=$(hc run --bg --json --no-parent --cwd "$cwd" \
      --label "herdr.space=$hc_space" --label "herdr.tab=$tab" -- hunk "$@")
    pane=$(printf '%s' "$created" | grep -oE '"address": *"[^"]+"' | head -n 1 | cut -d'"' -f4)
    if [ -z "$pane" ]; then
      echo "hunk-open: hc run returned no terminal: $created" >&2
      exit 5
    fi
    if command -v herdr-app >/dev/null 2>&1; then
      for _ in $(seq 1 20); do
        if herdr-app do tab.rename "{\"id\":\"$tab\",\"name\":\"$label\"}" 2>/dev/null | grep -q '"ok": *true'; then
          break
        fi
        sleep 0.5
      done
    fi
    location="Herdr app tab $label, hc terminal $pane"
    ;;
  herdr)
    created=$(herdr tab create --cwd "$cwd" --label "$label" --no-focus)
    pane=$(printf '%s' "$created" | grep -oE '"pane_id": *"[^"]+"' | head -n 1 | cut -d'"' -f4)
    tab=$(printf '%s' "$created" | grep -oE '"tab_id": *"[^"]+"' | head -n 1 | cut -d'"' -f4)
    if [ -z "$pane" ]; then
      echo "hunk-open: herdr tab create returned no pane: $created" >&2
      exit 5
    fi
    herdr pane run "$pane" "$command_line" >/dev/null
    location="herdr tab $tab ($label), pane $pane"
    ;;
  tmux)
    pane=$(tmux new-window -d -P -F '#{pane_id}' -c "$cwd" -n "$label")
    tmux send-keys -t "$pane" "$command_line" Enter
    location="tmux window \"$label\", pane $pane"
    ;;
esac

deadline=$((SECONDS + WAIT_SECONDS))
while [ "$SECONDS" -lt "$deadline" ]; do
  session=$(comm -13 <(printf '%s\n' "$before") <(session_ids) | head -n 1)
  if [ -n "$session" ]; then
    echo "session=$session"
    echo "location=$location"
    exit 0
  fi
  sleep 0.5
done

echo "hunk-open: no new Hunk session within ${WAIT_SECONDS}s; read $location for the error" >&2
echo "location=$location"
exit 5
