#!/usr/bin/env bash
# Downloads the dictionary named in assets/dictionary/manifest.json, checks its SHA-256
# and unpacks it to assets/dictionary/dictionary.sqlite.
# Usage: scripts/fetch-dictionary.sh [--dev]
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
MANIFEST="${DILIBOOK_MANIFEST:-$ROOT/assets/dictionary/manifest.json}"
OUT_DIR="${DILIBOOK_DICT_DIR:-$ROOT/assets/dictionary}"
VARIANT="release"
case "${1:-}" in
  --dev) VARIANT="dev" ;;
  "") ;;
  *) echo "usage: $0 [--dev]" >&2; exit 2 ;;
esac

read -r URL SHA < <(python3 - "$MANIFEST" "$VARIANT" <<'PY'
import json, sys
manifest = json.load(open(sys.argv[1], encoding="utf-8"))
item = manifest.get("dev") if sys.argv[2] == "dev" else manifest
item = item or {}
print(item.get("url") or "-", item.get("sha256") or "-")
PY
)
if [ "$URL" = "-" ] || [ "$SHA" = "-" ]; then
  echo "no dictionary release in $MANIFEST yet; run scripts/publish-dictionary.sh first" >&2
  exit 1
fi

mkdir -p "$OUT_DIR"
TMP="$(mktemp "$OUT_DIR/.download.XXXXXX")"
trap 'rm -f "$TMP" "$TMP.sqlite"' EXIT

echo "Downloading $URL"
curl -fL --retry 3 -o "$TMP" "$URL"
ACTUAL="$(python3 -c 'import hashlib,sys; print(hashlib.sha256(open(sys.argv[1],"rb").read()).hexdigest())' "$TMP")"
if [ "$ACTUAL" != "$SHA" ]; then
  echo "checksum mismatch for $URL: expected $SHA, got $ACTUAL" >&2
  exit 1
fi
gunzip -c "$TMP" > "$TMP.sqlite"
mv "$TMP.sqlite" "$OUT_DIR/dictionary.sqlite"
echo "Wrote $OUT_DIR/dictionary.sqlite"
