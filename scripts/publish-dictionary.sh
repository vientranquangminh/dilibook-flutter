#!/usr/bin/env bash
# Publishes a dictionary build as the GitHub release dictionary-v<version> and points
# assets/dictionary/manifest.json at it.
# Usage: scripts/publish-dictionary.sh <version>
# Needs: gh (signed in), and both builds of that version in tools/dictionary_pipeline/out:
#   python -m dilibook_dict build --data-version <version>
#   python -m dilibook_dict build --limit 500 --data-version <version>
set -euo pipefail

VERSION="${1:-}"
if ! [[ "$VERSION" =~ ^[0-9]{8}\.[0-9]+$ ]]; then
  echo "usage: $0 <version>   (format YYYYMMDD.N, e.g. 20261208.1)" >&2
  exit 2
fi

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
OUT="$ROOT/tools/dictionary_pipeline/out"
FULL="$OUT/dictionary-v$VERSION.sqlite.gz"
DEV="$OUT/dictionary-dev-v$VERSION.sqlite.gz"
REPORT="$OUT/report.json"
LICENCE="$ROOT/assets/dictionary/LICENSE-DATA.md"
for file in "$FULL" "$DEV" "$REPORT" "$LICENCE"; do
  [ -f "$file" ] || { echo "missing $file" >&2; exit 1; }
done

REMOTE="$(git -C "$ROOT" remote get-url origin)"
REPO="$(echo "$REMOTE" | sed -E 's#(git@github.com:|https://github.com/)##; s#\.git$##')"
TAG="dictionary-v$VERSION"

gh release create "$TAG" "$FULL" "$DEV" "$REPORT" "$LICENCE" \
  --repo "$REPO" \
  --title "Dictionary data $VERSION" \
  --notes "Dilibook dictionary data $VERSION. Data licence: CC BY-SA 4.0 (see LICENSE-DATA.md)."

python3 - "$ROOT/assets/dictionary/manifest.json" "$REPO" "$TAG" "$VERSION" "$FULL" "$DEV" <<'PY'
import hashlib, json, os, sys
manifest_path, repo, tag, version, full, dev = sys.argv[1:]

def item(path):
    with open(path, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    name = os.path.basename(path)
    return {"version": version, "url": f"https://github.com/{repo}/releases/download/{tag}/{name}", "sha256": sha}

manifest = item(full)
manifest["dev"] = item(dev)
with open(manifest_path, "w", encoding="utf-8") as f:
    json.dump(manifest, f, indent=2)
    f.write("\n")
PY
echo "Published $TAG; commit assets/dictionary/manifest.json"
