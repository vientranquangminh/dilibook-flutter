#!/usr/bin/env bash
# Runs the AI enrich or review step over chunk files with Claude Code or Codex.
# Usage: run_chunks.sh --tool claude|codex --step enrich|review [--max N]
#                      [--allow-same-tool] [--release-stale]
set -uo pipefail

usage() {
  sed -n '3,4p' "$0" | sed 's/^# //' >&2
  exit 2
}

TOOL=""
STEP=""
MAX=0
ALLOW_SAME=0
RELEASE_STALE=0
while [ $# -gt 0 ]; do
  case "$1" in
    --tool) TOOL="${2:-}"; shift 2 ;;
    --step) STEP="${2:-}"; shift 2 ;;
    --max) MAX="${2:-}"; shift 2 ;;
    --allow-same-tool) ALLOW_SAME=1; shift ;;
    --release-stale) RELEASE_STALE=1; shift ;;
    *) usage ;;
  esac
done
case "$TOOL" in claude|codex) ;; *) usage ;; esac
case "$STEP" in enrich|review) ;; *) usage ;; esac
case "$MAX" in ''|*[!0-9]*) usage ;; esac

cd "$(dirname "$0")" || exit 2
WORK="${DILIBOOK_WORK_DIR:-work}"
PYTHON="${PYTHON:-python3}"
if [ "$STEP" = enrich ]; then
  IN=chunks; OUT=enriched; INSTRUCTIONS=work/INSTRUCTIONS-enrich.md
else
  IN=enriched; OUT=reviewed; INSTRUCTIONS=work/INSTRUCTIONS-review.md
fi
mkdir -p "$WORK/claims" "$WORK/$OUT"

if [ "$RELEASE_STALE" = 1 ]; then
  find "$WORK/claims" -mindepth 1 -maxdepth 1 -type d -mmin +120 -exec rm -rf {} +
fi

run_agent() {
  local chunk="$1" prompt="$2"
  if [ -n "${DILIBOOK_AGENT_CMD:-}" ]; then
    # shellcheck disable=SC2086
    $DILIBOOK_AGENT_CMD "$TOOL" "$STEP" "$chunk" "$prompt"
  elif [ "$TOOL" = claude ]; then
    claude -p "$prompt" --permission-mode acceptEdits
  else
    codex exec --full-auto "$prompt"
  fi
}

enriched_by() {
  "$PYTHON" -c 'import json,sys; print(json.load(open(sys.argv[1])).get("tool",""))' "$1" 2>/dev/null
}

done_count=0
for input in "$WORK/$IN"/*.json; do
  [ -e "$input" ] || continue
  chunk="$(basename "$input" .json)"
  output="$WORK/$OUT/$chunk.json"
  [ -e "$output" ] && continue
  if [ "$STEP" = review ] && [ "$ALLOW_SAME" = 0 ] && [ "$(enriched_by "$input")" = "$TOOL" ]; then
    continue
  fi
  claim="$WORK/claims/$chunk.$STEP"
  mkdir "$claim" 2>/dev/null || continue
  echo "$TOOL" > "$claim/tool"

  if [ "$STEP" = enrich ]; then
    prompt="Follow $INSTRUCTIONS for chunk $chunk. Input: $WORK/chunks/$chunk.json. Output: $output. Schema: schemas/enriched.schema.json. Write only the output file."
  else
    prompt="Follow $INSTRUCTIONS for chunk $chunk. Input: $WORK/chunks/$chunk.json and $WORK/enriched/$chunk.json. Output: $output. Schema: schemas/reviewed.schema.json. Write only the output file."
  fi

  echo "[$TOOL $STEP] chunk $chunk"
  if ! run_agent "$chunk" "$prompt"; then
    rm -f "$output"
    rm -rf "$claim"
    echo "[$TOOL $STEP] agent stopped on chunk $chunk (usage limit or error); run again later" >&2
    exit 3
  fi

  if [ ! -e "$output" ] || ! "$PYTHON" -m dilibook_dict validate --kind "$OUT" --chunk "$WORK/chunks/$chunk.json" "$output"; then
    echo "[$TOOL $STEP] chunk $chunk: output missing or invalid, deleted" >&2
    rm -f "$output"
  fi
  rm -rf "$claim"

  done_count=$((done_count + 1))
  if [ "$MAX" -gt 0 ] && [ "$done_count" -ge "$MAX" ]; then
    break
  fi
done
echo "[$TOOL $STEP] finished $done_count chunk(s)"
