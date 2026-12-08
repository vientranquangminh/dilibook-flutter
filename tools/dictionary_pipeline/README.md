# Dilibook dictionary pipeline

Builds the Dilibook dictionary (`dictionary-v<version>.sqlite.gz`) from open sources and
splits the words into chunk files for later AI enrichment. Design: §5 of
`docs/superpowers/specs/2026-12-08-dilibook-v1-design.md`.

## Set up

```bash
pip install -e 'tools/dictionary_pipeline[dev]'
cd tools/dictionary_pipeline
python -m pytest
```

## Build the dictionary

Run where kaikki.org, github.com and manythings.org are reachable. Downloads (~3 GB) go
to `cache/`, builds to `out/`; both are git-ignored.

```bash
python -m dilibook_dict download                       # once; records sha256 + licences
python -m dilibook_dict build --limit 500              # dev build: dictionary-dev-v<V>.sqlite.gz
python -m dilibook_dict build --data-version 20261208.1   # full ~30k build + out/report.html
```

`build` reads every finished AI chunk in `work/` and builds those headwords at the full
tier; every other headword is basic tier. Read `out/report.html` after each build.

## Improve words with AI (optional, chunk by chunk)

```bash
python -m dilibook_dict chunks                         # writes new work/chunks/NNNN.json, never rewrites old ones
./run_chunks.sh --tool claude --step enrich --max 3    # Claude Code (Pro subscription)
./run_chunks.sh --tool codex  --step review --max 3    # Codex CLI (ChatGPT Plus) reviews Claude's chunks
python -m dilibook_dict build --data-version 20261215.1   # rebuild: those headwords become full tier
```

- One tool enriches, the other reviews; `--allow-same-tool` overrides that.
- Each chunk is claimed under `work/claims/` so both tools can run at once. When a
  subscription hits its usage limit the runner stops (exit 3); run it again later and it
  continues. `--release-stale` frees claims older than 2 hours left by a crash.
- Invalid output is deleted and the chunk is tried again on the next run.
- `python -m dilibook_dict validate --kind enriched work/enriched/0001.json` checks a
  file by hand.
- Commit `work/chunks/`, `work/enriched/` and `work/reviewed/` so the work is kept.

## Publish

See `scripts/publish-dictionary.sh` (uploads the archive as a GitHub release asset and
updates `assets/dictionary/manifest.json`) and `scripts/fetch-dictionary.sh` (downloads it
for an app build).
