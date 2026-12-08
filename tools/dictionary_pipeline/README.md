# Dilibook dictionary pipeline

Builds the Dilibook dictionary (`dictionary-v<version>.sqlite.gz`) from open sources and
splits the words into chunk files for later AI enrichment. Design: §5 of
`docs/superpowers/specs/2026-12-08-dilibook-v1-design.md`.

```bash
pip install -e 'tools/dictionary_pipeline[dev]'
cd tools/dictionary_pipeline
python -m pytest
```
