# Dilibook: review one enriched chunk

You check another model's enrichment of one chunk. You never rewrite anything: you only
judge.

## Files

- Read `work/chunks/<NNNN>.json` (the source data) and `work/enriched/<NNNN>.json` (the
  enrichment). The chunk number is given in the prompt.
- Write `work/reviewed/<NNNN>.json`. Write only that file. Do not edit anything else.
- The output must validate against `schemas/reviewed.schema.json`.

## What to check, per enriched sense

1. The `source_id` exists in the source item, and the definition describes that source
   sense (its `gloss`), not a different one.
2. `definition_en` is correct, plain learner English, and not copied from a published
   dictionary.
3. `meaning_vi` is a correct Vietnamese equivalent for this sense (not for another sense
   of the word).
4. The example uses the word in this sense and its Vietnamese translation is correct.

## Verdicts

- `ok`: all four checks pass. `reason` may be empty.
- `doubtful`: any check fails or you are not sure. `reason`: one short line saying what is
  wrong (in English).

Return one verdict for every sense of every item, in the same order as the enriched file.
Set `"tool"` to `claude` or `codex` and `"model"` to the model you are running as. Output
JSON only.

## Output shape

```json
{"chunk": "0001", "tool": "codex", "model": "<model>", "items": [
  {"key": "bank|noun", "senses": [
    {"source_id": "<16 hex chars>", "verdict": "ok", "reason": ""},
    {"source_id": "<16 hex chars>", "verdict": "doubtful",
     "reason": "meaning_vi 'bờ' belongs to the river sense"}]}]}
```
