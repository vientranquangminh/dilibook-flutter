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

From the real chunks (`bank|noun` in 0025, `run|verb` in 0010, `light|noun` in 0016). Only
the output items are shown; open the chunk to see the full input.

### `bank|noun`

Kept: money (main sense), river edge, a slope of earth. Dropped: the card-game controller
and the joint fund (rare or historical), the aircraft incline (technical, and the verb
covers it); the branch-office sense is folded into the main one by keeping only the main
one; the sea-bed sense is technical.

```json
{"key": "bank|noun", "senses": [
  {"source_id": "ec953f884d651b87", "guideword": "money",
   "definition_en": "an organization where people keep their money, borrow money and pay bills",
   "meaning_vi": "ngân hàng, nhà băng", "cefr": "A1",
   "example": {"en": "My sister works in a bank as a secretary.",
               "vi": "Chị của tôi làm thư ký ở ngân hàng.", "source": "tatoeba"}},
  {"source_id": "ef3d1e45ea211838", "guideword": "river",
   "definition_en": "the land along the side of a river or lake",
   "meaning_vi": "bờ (sông, hồ)", "cefr": "B1",
   "example": {"en": "We had a picnic on the bank of the river.",
               "vi": "Chúng tôi đi dã ngoại trên bờ sông.", "source": "generated"}},
  {"source_id": "4bbbb2291232da0c", "guideword": "slope",
   "definition_en": "a raised area of ground that slopes at the sides",
   "meaning_vi": "đê, gò, bờ dốc", "cefr": "B2",
   "example": {"en": "The children rolled down the grassy bank.",
               "vi": "Bọn trẻ lăn xuống con dốc phủ cỏ.", "source": "generated"}}]}
```

### `run|verb`

Kept: move fast on foot, hurry, cover a distance, take part in a race, drive someone
somewhere. Dropped: "complete a course in a given time" and "move smoothly" (too narrow
for learners); "cause to move quickly" is kept only if it is common, so here it is
dropped.

```json
{"key": "run|verb", "senses": [
  {"source_id": "a590b10ce282df2a", "guideword": "move fast",
   "definition_en": "to move very quickly on your legs, faster than walking",
   "meaning_vi": "chạy", "cefr": "A1",
   "example": {"en": "Run, and you might still catch the train!",
               "vi": "Chạy đi, có thể bạn vẫn kịp chuyến tàu!", "source": "wiktionary"}},
  {"source_id": "18f2bae057d4d53b", "guideword": "hurry",
   "definition_en": "to go somewhere quickly because you are in a hurry",
   "meaning_vi": "chạy vội, vội vã", "cefr": "A2",
   "example": {"en": "I have been running all over the building looking for him.",
               "vi": "Tôi đã chạy khắp toà nhà để tìm anh ấy.", "source": "wiktionary"}},
  {"source_id": "4b767d0f95d62f85", "guideword": "distance",
   "definition_en": "to run a particular distance or course",
   "meaning_vi": "chạy (một quãng đường)", "cefr": "B1",
   "example": {"en": "I can run a mile in eight minutes.",
               "vi": "Tôi có thể chạy một dặm trong tám phút.", "source": "generated"}},
  {"source_id": "dd6501f5bada6d23", "guideword": "race",
   "definition_en": "to take part in a race",
   "meaning_vi": "chạy đua, thi chạy", "cefr": "B1",
   "example": {"en": "The horse will run in the big race next year.",
               "vi": "Con ngựa sẽ chạy trong cuộc đua lớn năm sau.", "source": "wiktionary"}},
  {"source_id": "ed47a7d62707e9c0", "guideword": "drive",
   "definition_en": "to take someone somewhere in a car, usually for a short trip",
   "meaning_vi": "chở, đưa (ai đi đâu)", "cefr": "B2",
   "example": {"en": "Could you run me over to the store?",
               "vi": "Bạn có thể chở tôi ra cửa hàng không?", "source": "wiktionary"}}]}
```

### `light|noun`

Kept: brightness, a lamp. Dropped: the two physics senses (technical), the traffic light,
enlightenment and the notable person (less central for a short entry). The
"source of light" sense is merged into the lamp sense by keeping only the clearer one.

```json
{"key": "light|noun", "senses": [
  {"source_id": "6cfdfda1ffcf9799", "guideword": "brightness",
   "definition_en": "the brightness from the sun, a fire or a lamp that lets you see things",
   "meaning_vi": "ánh sáng", "cefr": "A1",
   "example": {"en": "Water reflects light.", "vi": "Nước phản chiếu ánh sáng.",
               "source": "tatoeba"}},
  {"source_id": "25b7d050b8a8b31d", "guideword": "lamp",
   "definition_en": "a lamp or other thing that gives light, such as an electric bulb",
   "meaning_vi": "đèn", "cefr": "A1",
   "example": {"en": "We turned off all the lights and went to sleep.",
               "vi": "Chúng tôi tắt hết đèn rồi đi ngủ.", "source": "wiktionary"}}]}
```
