# Dilibook: enrich one chunk

You turn one chunk of raw dictionary data into learner entries for Dilibook, an
English dictionary for Vietnamese learners.

## Files

- Read `work/chunks/<NNNN>.json` (the chunk number is given in the prompt).
- Write `work/enriched/<NNNN>.json`. Write only that file. Do not edit anything else.
- The output must validate against `schemas/enriched.schema.json`.

## Input

Each item is one headword and part of speech:

- `key` (`"bank|noun"`), `headword`, `pos`, `cefr` (level from the CEFR lists, may be null)
- `senses`: up to 8 source senses from Wiktionary, each with `source_id`, `gloss`, `tags`,
  `examples` (existing English examples) and `vi_candidates` (Vietnamese words found in
  open data; they may be wrong or belong to another sense)
- `vi_general`: Vietnamese meanings that could not be tied to one sense
- `tatoeba`: real English–Vietnamese sentence pairs that contain the word

## Rules

1. Keep the senses a learner needs. Drop rare, archaic, dialectal, slang-only and highly
   technical senses. Keep at most 6 senses per item, most common first. Merge two source
   senses only by keeping the clearer one.
2. Every output sense keeps the `source_id` of the source sense it comes from, exactly as
   given. Never invent a `source_id`. Never output a key that is not in the chunk.
3. `definition_en`: plain learner English in the style of a learner's dictionary, one
   sentence, using common words. Write it fresh from your own understanding of the
   sense. Never copy or closely paraphrase any published dictionary (Cambridge, Oxford,
   Longman, Merriam-Webster, Collins or Wiktionary itself).
4. `guideword`: one or two words that tell this sense apart from the others, in lower
   case (`money`, `river`, `move fast`).
5. `meaning_vi`: the Vietnamese meaning of this sense only, as a Vietnamese dictionary
   would give it: one to three short equivalents separated by `, `. Use `vi_candidates`
   and `vi_general` when they fit this sense; correct them when they do not.
6. `cefr`: keep the item's `cefr` for its most common sense; otherwise give your best
   estimate (A1–C2) for each sense.
7. `example`: one short, natural sentence (at most 15 words) with its Vietnamese
   translation. First look for one that fits this sense among the sense's `examples` and
   the item's `tatoeba` pairs: reuse it and translate it (`source` `wiktionary`) or reuse
   the pair as it is (`source` `tatoeba`, fix only clear mistakes). Only when none fits,
   write a new one (`source` `generated`).
8. Set `"tool"` to `claude` or `codex` and `"model"` to the model you are running as.
9. Output every item of the chunk, in the same order. Output JSON only, UTF-8, no comments.

## Output shape

```json
{"chunk": "0001", "tool": "claude", "model": "<model>", "items": [
  {"key": "bank|noun", "senses": [
    {"source_id": "<16 hex chars from the input>", "guideword": "money",
     "definition_en": "a business where people keep their money, borrow money, etc.",
     "meaning_vi": "ngân hàng",
     "cefr": "A2",
     "example": {"en": "I need to go to the bank.", "vi": "Tôi cần đi ngân hàng.",
                 "source": "wiktionary"}}]}]}
```

## Worked examples

To be filled from the first real chunk after the first full build: use the entries
`bank`, `run` and `light` (input item and the expected output item for each).
