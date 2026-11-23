#!/usr/bin/env bash
# Apply a batch of Hunk notes, read from stdin, after checking each note's size.
#
# The Hunk daemon drops the whole review session, the user's notes included,
# when one note body (summary, a blank line, rationale) exceeds 4096 bytes. 4095
# bytes is the largest body verified to work, so that is the default limit.
#
# Exit codes: 0 applied (or checked with --check), 1 a note is too large,
# 2 usage or malformed batch, 3 a required tool is missing; any other code
# comes from `hunk session comment apply`.
set -euo pipefail

MAX_BYTES=${HUNK_NOTE_MAX_BYTES:-4095}

usage() {
  cat <<'USAGE'
Usage: apply-notes.sh <session-id> [hunk apply options...] < batch.json
       apply-notes.sh --check < batch.json

The batch is the JSON that `hunk session comment apply --stdin` reads:
  {"comments":[{"filePath":"<path>","newLine":<n>,"summary":"...","rationale":"..."}]}
--check only reports the sizes. Set HUNK_NOTE_MAX_BYTES to change the limit.
USAGE
}

[ "$#" -ge 1 ] || { usage >&2; exit 2; }
case "$1" in
  -h|--help) usage; exit 0 ;;
  --check) check_only=true; shift; [ "$#" -eq 0 ] || { usage >&2; exit 2; } ;;
  -*) usage >&2; exit 2 ;;
  *) check_only=false; session=$1; shift ;;
esac
case "$MAX_BYTES" in ""|*[!0-9]*) printf 'HUNK_NOTE_MAX_BYTES must be a number\n' >&2; exit 2 ;; esac
command -v jq >/dev/null 2>&1 || { printf 'jq not found\n' >&2; exit 3; }

batch=$(cat)
if ! sizes=$(jq -r '
  if (type != "object") or ((.comments | type) != "array") or (.comments | length == 0) then
    error("expected {\"comments\":[...]} with at least one note")
  else
    .comments | to_entries[] | .key as $i | .value
    | if (.summary | type) != "string" then error("note \($i + 1) has no summary") else . end
    | [($i + 1), "\(.filePath // "?"):\(.newLine // .oldLine // "?")",
       ((.summary | utf8bytelength)
        + (if ((.rationale // "") | length) > 0 then 2 + (.rationale | utf8bytelength) else 0 end))]
    | @tsv
  end' <<<"$batch" 2>&1); then
  printf 'malformed batch: %s\n' "$sizes" >&2
  exit 2
fi

over=$(awk -F '\t' -v max="$MAX_BYTES" '$3 > max { printf "note %s (%s): %s bytes, over %s\n", $1, $2, $3, max }' <<<"$sizes")
if [ -n "$over" ]; then
  printf '%s\n' "$over" >&2
  printf 'Nothing applied. Shorten or split these notes: Hunk drops the whole session on a larger note.\n' >&2
  exit 1
fi

if [ "$check_only" = true ]; then
  awk -F '\t' 'BEGIN { m = 0 } { if ($3 > m) m = $3 } END { printf "ok: %d notes, largest %d bytes\n", NR, m }' <<<"$sizes"
  exit 0
fi

command -v hunk >/dev/null 2>&1 || { printf 'hunk not found\n' >&2; exit 3; }
printf '%s\n' "$batch" | hunk session comment apply "$session" --stdin "$@"
