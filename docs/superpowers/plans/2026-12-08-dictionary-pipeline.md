# Dictionary Pipeline Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A Python tool that downloads the open sources once, builds the full ~30,000-word
Dilibook dictionary as a basic-tier SQLite database (plus a ~500-word dev build), splits the
words into chunk files for later AI enrichment, and folds finished AI chunks back in as the
full tier.

**Architecture:** One package, `dilibook_dict`, under `tools/dictionary_pipeline/`. Each
source has a streaming parser that yields plain dataclasses; `select` picks headwords,
`merge` turns them into basic-tier entries, `ai_apply` upgrades entries that have validated
AI output, `build_db` writes SQLite, `report` writes the coverage report. A CLI ties the
stages together; a bash runner drives Claude Code / Codex over chunk files.

**Tech Stack:** Python 3.11+, stdlib `sqlite3` (FTS5), `wordfreq`, `jsonschema`, `pytest`;
bash for `run_chunks.sh`; `gh` for releases.

**Spec:** `docs/superpowers/specs/2026-12-08-dilibook-v1-design.md` (§5). This is plan 1 of
2; plan 2 (the app) follows once this one has produced a database.

## Global Constraints

- Code lives in `tools/dictionary_pipeline/`; package `dilibook_dict`; tests in
  `tools/dictionary_pipeline/tests/`; downloads in `tools/dictionary_pipeline/cache/` and
  build output in `tools/dictionary_pipeline/out/`, both git-ignored.
- Sources and licences, exactly as §5.1: English Wiktionary (kaikki.org wiktextract JSONL,
  CC BY-SA); Vietnamese Wiktionary English entries (CC BY-SA); Open English WordNet 2025
  (CC BY 4.0); CEFR-J 1.5 + Octanove (`olp-en-cefrj`, citation / CC BY-SA 4.0); Tatoeba
  eng↔vie (CC BY 2.0 FR); wordfreq (CC BY-SA 4.0). Hồ Ngọc Đức's GPL dictionary is not used
  directly.
- ~30,000 headwords selected by wordfreq frequency, plus every CEFR-list word.
- Basic tier: at most 4 senses per part of speech; full tier: at most 6. Chunk input: at
  most 8 source senses per part of speech.
- Dropped sense tags: `archaic`, `obsolete`, `rare`; also form-of / alt-of senses and senses
  whose only topics are in `NARROW_TOPICS`.
- Every basic sense has `reviewed = 0`.
- Chunks hold ~50 headwords, most frequent first; once written, a chunk file never changes
  and its number is never reused.
- AI outputs are keyed by `key` (`"<headword>|<pos>"`) and `source_id`, never by position.
- Large inputs are streamed line by line; nothing loads a whole source file into memory.
- Builds are deterministic: same inputs → byte-identical database (except `built_at`).
- Release asset name `dictionary-v<version>.sqlite.gz`; data version format
  `YYYYMMDD.N`; manifest at `assets/dictionary/manifest.json`; data licence CC BY-SA 4.0.
- Commits: Conventional Commits, author Minh Vien (`git config` in the repo), no AI
  attribution lines.

### Decisions beyond the spec (Task 1 writes them into the spec)

- **Sense ids come from the source sense**, not the guideword: `sense_id =
  hash(headword, pos, normalised Wiktionary gloss)`. Basic senses have no guideword, and AI
  must keep each sense's `source_id`, so ids survive the basic → full upgrade.
- **`entries.meaning_vi`** holds the word's general Vietnamese meaning: Vietnamese
  Wiktionary glosses that could not be tied to one English sense.
- **Relations and Tatoeba examples are per entry in the basic tier**: `relations` gets
  `entry_id` (with `sense_id` nullable); Tatoeba pairs go on the sense only when the
  entry's part of speech has a single kept sense, otherwise they are passed to the chunk
  for the AI to place.

## Review Focus

1. Inflected forms with their own Wiktionary entry (`went`, `children`, `better`) must never
   become headwords; they must appear in `forms` pointing at the lemma. → Tasks 3, 5.
2. Case and proper nouns: `May`/`may`, `Polish`/`polish`, `I`. Only lower-case lemmas plus
   `I` become headwords; proper-noun entries never do. → Task 5.
3. A rebuild with the same inputs, and the basic → full upgrade of an entry, keep every
   sense id unchanged. → Tasks 1, 10.
4. Broken AI output (invalid JSON, unknown `source_id`, more than 6 senses, unknown key)
   is rejected per entry, the entry stays basic, and the report lists it. → Task 10.
5. Wiki leftovers in glosses (`[[…]]`, `{{…}}`, trailing `.`, empty glosses, "Alternative
   form of …") are cleaned or dropped, in both the English and Vietnamese parsers. → Tasks 3, 4.

---

### Task 1: Package skeleton, models and stable ids

**Files:**
- Create: `tools/dictionary_pipeline/pyproject.toml`, `tools/dictionary_pipeline/README.md`
- Create: `tools/dictionary_pipeline/dilibook_dict/__init__.py`, `models.py`, `ids.py`
- Create: `tools/dictionary_pipeline/tests/test_ids.py`
- Create: `.github/workflows/dictionary-pipeline.yml`
- Modify: `.gitignore` (add `tools/dictionary_pipeline/cache/`, `tools/dictionary_pipeline/out/`,
  `tools/dictionary_pipeline/work/claims/`, `assets/dictionary/*.sqlite*`)
- Modify: `docs/superpowers/specs/2026-12-08-dilibook-v1-design.md` §5.5 (the three decisions above)

**Interfaces:**
- Produces (`models.py`, frozen/plain dataclasses):
  - `Example(text_en: str, text_vi: str | None, source: Literal["wiktionary","tatoeba","generated"])`
  - `SourceSense(source_id: str, gloss: str, tags: tuple[str, ...], topics: tuple[str, ...], examples: list[Example], vi_translations: list[str])`
  - `RawEntry(headword: str, pos: str, senses: list[SourceSense], ipa_uk: str | None, ipa_us: str | None, forms: list[str], form_of: str | None)`
  - `Sense(id: int, source_id: str, ord: int, guideword: str | None, definition_en: str, meaning_vi: str | None, cefr: str | None, reviewed: bool, examples: list[Example])`
  - `Entry(id: int, key: str, headword: str, pos: str, ipa_uk: str | None, ipa_us: str | None, cefr: str | None, freq_rank: int, tier: Literal["basic","full"], meaning_vi: str | None, senses: list[Sense], forms: list[str], synonyms: list[str], antonyms: list[str], tatoeba: list[Example])`
- Produces (`ids.py`): `entry_key(headword: str, pos: str) -> str` (`"bank|noun"`),
  `normalise_gloss(gloss: str) -> str`, `source_id(headword: str, pos: str, gloss: str) -> str`
  (first 16 hex chars of SHA-1 of `key + "\n" + normalise_gloss(gloss)`),
  `int_id(text: str) -> int` (first 15 hex chars of SHA-1 as int, fits SQLite and Dart int).

- [ ] **Step 1: Write the failing tests** in `tests/test_ids.py`:
  `test_source_id_is_stable` (same inputs → same id; `"A sum of money."` and
  `"a sum of money"` → same id), `test_source_id_differs_by_pos` (`bank|noun` ≠ `bank|verb`),
  `test_int_id_fits_signed_64_bit` (`0 <= int_id("x") < 2**63`),
  `test_entry_key` (`entry_key("bank", "noun") == "bank|noun"`).
- [ ] **Step 2: Run** `cd tools/dictionary_pipeline && python -m pytest tests/test_ids.py -v` → FAIL (module missing).
- [ ] **Step 3: Implement** `pyproject.toml` (deps `wordfreq`, `jsonschema`; dev `pytest`),
  `models.py`, `ids.py` as in Interfaces. `normalise_gloss`: lower-case, collapse spaces,
  strip trailing punctuation.
- [ ] **Step 4: Run** the same command → PASS.
- [ ] **Step 5: Add** `.github/workflows/dictionary-pipeline.yml`: on pull requests and pushes
  touching `tools/dictionary_pipeline/**`, set up Python 3.11, `pip install -e
  tools/dictionary_pipeline[dev]`, run `pytest`. Update `.gitignore` and spec §5.5.
- [ ] **Step 6: Commit** `build(dictionary): add the pipeline package with stable ids`.

### Task 2: Source registry and downloader

**Files:**
- Create: `dilibook_dict/sources.py`, `tests/test_sources.py`

**Interfaces:**
- Produces: `SOURCES: dict[str, SourceSpec]` with keys `wiktionary_en`, `wiktionary_vi`,
  `wordnet`, `cefrj`, `octanove`, `tatoeba_pairs`; `SourceSpec(name, url, filename, licence,
  attribution)`. `download_all(cache_dir: Path, sources=SOURCES, fetch=urlopen) -> dict[str, SourceRecord]`
  writes `cache/sources.json`; `SourceRecord(name, url, file, sha256, bytes, downloaded_at, licence, attribution)`.

- [ ] **Step 1: Write the failing tests**: `test_download_writes_file_and_record` (serve two
  small files with a local `http.server` fixture; record has the right sha256 and size),
  `test_download_skips_existing_complete_file` (second run makes no request),
  `test_partial_download_is_not_kept` (server drops the connection mid-file → no file under
  its final name, error raised; downloads go to `<file>.part` then rename).
- [ ] **Step 2: Run** `python -m pytest tests/test_sources.py -v` → FAIL.
- [ ] **Step 3: Implement** `sources.py`. Before writing URLs, open each source's download
  page and pin the current URL: kaikki English JSONL (`kaikki.org/dictionary/rawdata.html`);
  the Vietnamese-edition extraction if kaikki offers one, otherwise the latest
  `viwiktionary-*-pages-articles.xml.bz2` from `dumps.wikimedia.org` (then Task 4 parses it
  with `wiktextract`); OEWN 2025 WN-LMF XML (`en-word.net/downloads`); the two CSVs in
  `github.com/openlanguageprofiles/olp-en-cefrj`; Tatoeba's eng–vie sentence-pairs export.
  Record the licence and attribution text from each page.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): download and record the open sources`.

### Task 3: English Wiktionary parser

**Files:**
- Create: `dilibook_dict/wiktionary_en.py`, `dilibook_dict/filters.py`, `dilibook_dict/text.py`
- Create: `tests/fixtures/en_sample.jsonl` (hand-trimmed real lines for `bank` noun+verb,
  `run` verb, `went`, `children`, `May` proper noun, `may` verb, `set` noun with an
  archaic sense, one entry in another language), `tests/test_wiktionary_en.py`

**Interfaces:**
- Consumes: `ids.source_id`, models.
- Produces: `iter_raw_entries(path: Path) -> Iterator[RawEntry]` (only `lang_code == "en"`,
  pos in `KEPT_POS`), `clean_gloss(text: str) -> str | None` in `text.py`,
  `KEPT_POS`, `DROP_TAGS = {"archaic","obsolete","rare"}`, `NARROW_TOPICS` and
  `keep_sense(sense: SourceSense) -> bool` in `filters.py`.

- [ ] **Step 1: Write the failing tests**:
  `test_bank_noun_and_verb_are_separate_entries`,
  `test_went_is_form_of_go` (`RawEntry.form_of == "go"`, no senses kept),
  `test_lemma_forms_collected` (`children` in the forms of `child`),
  `test_ipa_uk_and_us` (Received-Pronunciation/UK → `ipa_uk`, General-American/US → `ipa_us`;
  an untagged single IPA fills both),
  `test_archaic_sense_dropped` (`set`), `test_other_language_skipped`,
  `test_vi_translations_attached_to_sense` (a translation with `code == "vi"` whose
  `sense` text overlaps the gloss lands in that sense's `vi_translations`),
  `test_clean_gloss` (`"[[money|Money]] kept {{lb|en|x}}."` → `"Money kept"`; `""` → `None`;
  `"Alternative form of colour"` → `None`).
- [ ] **Step 2: Run** `python -m pytest tests/test_wiktionary_en.py -v` → FAIL.
- [ ] **Step 3: Implement.** Stream with `json.loads` per line. Translation-to-sense
  matching: content-word Jaccard ≥ 0.3 between the translation's `sense` and the gloss,
  best match wins; unmatched `vi` translations go to the first sense.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): parse english wiktionary entries`.

### Task 4: Vietnamese Wiktionary parser

**Files:**
- Create: `dilibook_dict/wiktionary_vi.py`, `tests/fixtures/vi_sample.jsonl`,
  `tests/test_wiktionary_vi.py`

**Interfaces:**
- Produces: `load_vi_glosses(path: Path) -> dict[str, list[str]]`, keyed by `entry_key`
  of English words, values cleaned Vietnamese glosses in source order.

- [ ] **Step 1: Write the failing tests**: `test_english_word_glosses_loaded`
  (`bank|noun` → `["Bờ (sông, hồ).", …]` cleaned to `["bờ (sông, hồ)", "ngân hàng"]`),
  `test_vietnamese_pos_names_mapped` (`Danh từ`→`noun`, `Động từ`→`verb`, `Tính từ`→`adj`,
  `Phó từ`→`adv`, `Giới từ`→`prep`, `Đại từ`→`pron`, `Liên từ`→`conj`, `Thán từ`→`intj`),
  `test_non_english_entries_skipped`, `test_markup_cleaned` (reuses `clean_gloss`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** for the format Task 2 pinned (kaikki JSONL, or the output of
  running `wiktextract` on the dump with `--language-code vi`; build the fixture from the
  real format).
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): parse vietnamese wiktionary glosses`.

### Task 5: Frequency, CEFR and headword selection

**Files:**
- Create: `dilibook_dict/frequency.py`, `dilibook_dict/cefr.py`, `dilibook_dict/select.py`
- Create: `tests/fixtures/cefrj_sample.csv`, `tests/fixtures/octanove_sample.csv`, `tests/test_select.py`

**Interfaces:**
- Consumes: `iter_raw_entries`.
- Produces: `rank_of(word: str) -> int | None` (1-based rank in `wordfreq.top_n_list("en", 100_000)`);
  `load_cefr(cefrj: Path, octanove: Path) -> dict[str, str]` keyed by `entry_key`;
  `select_headwords(entries: Iterable[RawEntry], cefr: dict[str, str], limit: int = 30_000) -> Selection`
  with `Selection(entries: list[RawEntry], forms: dict[str, str], ranks: dict[str, int])`
  — `forms` maps an inflected form to its lemma headword, `ranks` maps `entry_key` to rank.

- [ ] **Step 1: Write the failing tests** (wordfreq is real; entries come from the Task 3
  fixture plus a few constructed `RawEntry`s):
  `test_form_entries_never_selected` (`went` not a headword; `forms["went"] == "go"`),
  `test_proper_nouns_excluded_but_i_kept` (`May` out, `may` in, `I` in),
  `test_limit_counts_headwords_not_entries` (`bank` noun+verb = one headword),
  `test_cefr_words_added_beyond_limit` (a CEFR word ranked past `limit` is still selected),
  `test_multiword_kept_when_frequent` (`look after` kept: every token zipf ≥ 3.0 and the
  phrase zipf ≥ 2.5; a rare phrase dropped),
  `test_rank_is_best_of_lemma_and_forms`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Selection is two-pass over the stream: pass 1 collects form-of
  links and candidate lemmas with their ranks, pass 2 keeps entries of selected headwords.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): select headwords by frequency and cefr`.

### Task 6: WordNet relations and Tatoeba examples

**Files:**
- Create: `dilibook_dict/wordnet.py`, `dilibook_dict/tatoeba.py`
- Create: `tests/fixtures/oewn_sample.xml`, `tests/fixtures/tatoeba_sample.tsv`,
  `tests/test_wordnet.py`, `tests/test_tatoeba.py`

**Interfaces:**
- Produces: `load_relations(path: Path, keys: set[str]) -> dict[str, tuple[list[str], list[str]]]`
  (`entry_key` → (synonyms, antonyms), at most 8 each, lemmas only, the word itself excluded);
  `load_pairs(path: Path, forms: dict[str, str], headwords: set[str]) -> dict[str, list[Example]]`
  (headword → up to 3 pairs, source `"tatoeba"`, English side ≤ 12 words, shortest first).

- [ ] **Step 1: Write the failing tests**: `test_synonyms_from_synset` (`big|adj` has
  `large`), `test_antonyms` (`big|adj` has `small`), `test_word_not_its_own_synonym`,
  `test_pairs_found_through_forms` ("She went home." counts for `go`),
  `test_long_sentences_skipped`, `test_pairs_capped_at_three_shortest_first`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** with `xml.etree.ElementTree.iterparse` (clear elements as you go)
  and a TSV reader; tokenise English with a lower-case word regex.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): add wordnet relations and tatoeba pairs`.

### Task 7: Merge into basic-tier entries

**Files:**
- Create: `dilibook_dict/merge.py`, `dilibook_dict/vi_match.py`, `tests/test_merge.py`

**Interfaces:**
- Consumes: `Selection`, `load_vi_glosses` output, `load_cefr` output, `load_relations`
  output, `load_pairs` output.
- Produces: `merge_basic(selection, vi, cefr, relations, pairs) -> list[Entry]` sorted by
  `(freq_rank, headword, pos)`; `assign_vi(senses: list[SourceSense], vi_glosses: list[str]) -> tuple[dict[str, str], str | None]`
  in `vi_match.py` (per-`source_id` meanings, general meaning).

- [ ] **Step 1: Write the failing tests**:
  `test_basic_keeps_at_most_four_senses`, `test_basic_senses_unreviewed`,
  `test_sense_ids_from_source` (`Sense.id == int_id(source_id)`),
  `test_vi_from_translation_table_first` (a sense with `vi_translations` gets them joined
  with `", "`),
  `test_single_sense_gets_vi_wiktionary_glosses` (one kept sense + Vietnamese Wiktionary
  glosses → the first two joined with `"; "`),
  `test_unmatched_vi_becomes_general_meaning` (several senses → `Entry.meaning_vi`),
  `test_tatoeba_on_sense_only_when_single_sense` (otherwise in `Entry.tatoeba`),
  `test_wiktionary_example_kept_first` (one example per basic sense, Wiktionary before Tatoeba).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): merge sources into basic entries`.

### Task 8: SQLite builder

**Files:**
- Create: `dilibook_dict/build_db.py`, `tests/test_build_db.py`

**Interfaces:**
- Consumes: `list[Entry]`, `dict[str, str]` forms, `dict[str, SourceRecord]`.
- Produces: `build_database(entries, forms, sources, out_path: Path, data_version: str) -> Path`
  writing the §5.5 schema (with Task 1's changes) and `gzip_copy(path: Path) -> Path`
  producing `dictionary-v<data_version>.sqlite.gz`.

- [ ] **Step 1: Write the failing tests** (two small merged entries):
  `test_tables_and_indexes_exist`, `test_meta_has_version_and_sources`
  (`data_version`, `built_at`, `sources` JSON with licences),
  `test_forms_lookup` (`SELECT entry_id FROM forms WHERE form='went'` → `go`'s id),
  `test_fts_prefix_and_vietnamese` (`search MATCH 'ban*'` finds `bank`; `'ngan hang'`
  finds `bank` thanks to `remove_diacritics 2`),
  `test_build_is_deterministic` (two builds → identical rows in every table),
  `test_gzip_name` (`dictionary-v20261208.1.sqlite.gz`).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** `search` is `fts5(headword, meaning_vi, tokenize='unicode61
  remove_diacritics 2', prefix='2 3')` with `rowid = entries.id`; `meaning_vi` there joins
  the entry's general and per-sense meanings. Indexes on `entries(headword)`, `forms(form)`,
  `senses(entry_id)`, `examples(sense_id)`, `relations(entry_id)`. Insert in sorted order,
  then `VACUUM`.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): build the sqlite dictionary`.

### Task 9: Chunk files, instructions and schemas

**Files:**
- Create: `dilibook_dict/chunks.py`, `tests/test_chunks.py`
- Create: `tools/dictionary_pipeline/schemas/enriched.schema.json`, `reviewed.schema.json`
- Create: `tools/dictionary_pipeline/work/INSTRUCTIONS-enrich.md`, `INSTRUCTIONS-review.md`

**Interfaces:**
- Consumes: `Selection`, merged `list[Entry]`.
- Produces: `write_new_chunks(entries: list[Entry], raw: dict[str, RawEntry], work_dir: Path, size: int = 50) -> list[Path]`.
  Chunk JSON: `{"chunk": "0001", "items": [{"key", "headword", "pos", "cefr", "senses":
  [{"source_id", "gloss", "tags", "examples", "vi_candidates"}], "vi_general", "tatoeba"}]}`.
- Produces (schemas): enriched `{"chunk", "tool", "model", "items": [{"key", "senses":
  [{"source_id", "guideword", "definition_en", "meaning_vi", "cefr", "example": {"en", "vi",
  "source"}}]}]}`, `senses` 1–6 items, `cefr` one of A1–C2, `source` one of
  `wiktionary|tatoeba|generated`; reviewed `{"chunk", "tool", "model", "items": [{"key",
  "senses": [{"source_id", "verdict": "ok"|"doubtful", "reason"}]}]}`.

- [ ] **Step 1: Write the failing tests**:
  `test_chunks_group_all_pos_of_a_headword`, `test_chunks_most_frequent_first`,
  `test_existing_chunks_never_rewritten` (second call adds only entries not in any existing
  chunk, numbering continues after the highest),
  `test_chunk_input_trimmed` (≤ 8 senses per pos, no etymology or other-language fields),
  `test_schemas_accept_and_reject` (a valid enriched sample passes; 7 senses, a missing
  `source_id` or `cefr: "D1"` fail).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** `chunks.py` and the two schemas.
- [ ] **Step 4: Write** the instruction files: input/output paths, the rules of spec §5.2
  steps 5 and 6 (learner English, written fresh and never copied from any dictionary;
  guideword; per-sense Vietnamese; one example, reuse-and-translate first; drop rare,
  archaic, technical; keep each `source_id`; review never rewrites), the schema, and three
  worked examples taken from the first real chunk after Task 13's run (until then, mark the
  examples section with the entries to use: `bank`, `run`, `light`).
- [ ] **Step 5: Run** → PASS.
- [ ] **Step 6: Commit** `feat(dictionary): write chunk files and ai instructions`.

### Task 10: Validate and apply AI output

**Files:**
- Create: `dilibook_dict/ai_apply.py`, `tests/test_ai_apply.py`

**Interfaces:**
- Consumes: merged `list[Entry]`, `work_dir`, schemas.
- Produces: `validate_file(path: Path, kind: Literal["enriched","reviewed"]) -> list[str]`
  (errors, empty when valid);
  `apply_ai(entries: list[Entry], work_dir: Path) -> ApplyResult` with
  `ApplyResult(entries: list[Entry], upgraded: int, rejected: list[tuple[str, str]])`
  (`(key, reason)`).

- [ ] **Step 1: Write the failing tests**:
  `test_valid_enriched_upgrades_entry_to_full` (tier `full`, guideword and definition from
  the output, `Sense.id` unchanged from the basic sense),
  `test_review_ok_sets_reviewed_and_doubtful_does_not`,
  `test_missing_review_leaves_unreviewed`,
  `test_unknown_source_id_rejects_entry` (entry stays basic; `rejected` names it),
  `test_unknown_key_rejected`, `test_invalid_json_file_rejected_whole_file`,
  `test_dropped_senses_removed` (senses absent from the output disappear from the full entry).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Read `enriched/*.json` and `reviewed/*.json`; index by key.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): apply validated ai chunks as the full tier`.

### Task 11: Chunk runner for Claude Code and Codex

**Files:**
- Create: `tools/dictionary_pipeline/run_chunks.sh`, `tests/test_run_chunks.py`

**Interfaces:**
- Consumes: `work/chunks`, `work/INSTRUCTIONS-*.md`, `python -m dilibook_dict validate`.
- Produces: `run_chunks.sh --tool claude|codex --step enrich|review [--max N] [--allow-same-tool] [--release-stale]`.

- [ ] **Step 1: Write the failing tests** (pytest runs the script with
  `DILIBOOK_AGENT_CMD` pointing at a stub that writes a canned output file):
  `test_skips_finished_chunks`, `test_claim_prevents_double_work` (an existing
  `claims/0001.enrich` directory makes it skip 0001),
  `test_invalid_output_deleted_and_claim_released`,
  `test_agent_failure_stops_loop_and_releases_claim` (stub exits 1 → loop stops, exit code 3),
  `test_review_refuses_same_tool` (chunk enriched by `claude` is skipped by `--tool claude
  --step review` unless `--allow-same-tool`),
  `test_max_limits_chunks`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement.** Claim with `mkdir claims/<n>.<step>` (atomic) and a `tool`
  file inside; agent commands: `claude -p "<prompt>" --permission-mode acceptEdits` and
  `codex exec --full-auto "<prompt>"` (check both with `--help` first and adjust flags);
  the prompt names the instruction file, the input chunk and the output path; after the
  agent exits, validate, then release the claim. `--release-stale` removes claims older
  than 2 hours.
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): run chunks through claude code or codex`.

### Task 12: Coverage report

**Files:**
- Create: `dilibook_dict/report.py`, `tests/test_report.py`

**Interfaces:**
- Produces: `write_report(entries: list[Entry], apply: ApplyResult, out_dir: Path, seed: int = 8) -> dict`
  writing `report.json` and `report.html`.

- [ ] **Step 1: Write the failing test** `test_report_numbers`: on a fixture of 4 entries,
  the dict has `headwords`, `entries`, `senses`, `tiers` (`basic`/`full` counts),
  `senses_with_vi_pct`, `entries_with_any_vi_pct`, `ipa_uk_pct`, `ipa_us_pct`, `cefr_pct`,
  `doubtful_pct`, `rejected` (list), and `sample` of `min(100, entries)` keys, the same
  for the same seed.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement**; the HTML is one static page: the numbers, then each sample
  entry as the app would show it (headword, IPA, senses, Vietnamese, examples).
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): report coverage and sample entries`.

### Task 13: CLI and end-to-end build

**Files:**
- Create: `dilibook_dict/__main__.py`, `tests/test_cli.py`
- Modify: `tools/dictionary_pipeline/README.md` (how to download, build, chunk, run AI, rebuild)

**Interfaces:**
- Consumes: everything above.
- Produces: `python -m dilibook_dict download`, `build [--limit N] [--data-version V] [--out DIR]`,
  `chunks`, `validate PATH --kind enriched|reviewed`, `report`. `build` runs parse → select
  → merge → apply_ai → build_database → gzip → report; `--limit 500` is the dev build
  (written as `dictionary-dev-v<V>.sqlite.gz`).

- [ ] **Step 1: Write the failing test** `test_build_end_to_end_on_fixtures`: with a
  `cache/` of fixture files and a stubbed wordfreq rank table, `build --limit 3
  --data-version 20261208.1` exits 0, the database has 3 headwords, `report.json` exists,
  and running it twice gives identical table contents.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** with `argparse`.
- [ ] **Step 4: Run** the whole suite `python -m pytest -v` → PASS.
- [ ] **Step 5: Commit** `feat(dictionary): add the pipeline cli`.

### Task 14: Release and fetch scripts

**Files:**
- Create: `scripts/publish-dictionary.sh`, `scripts/fetch-dictionary.sh`,
  `assets/dictionary/manifest.json`, `assets/dictionary/LICENSE-DATA.md`
- Create: `tools/dictionary_pipeline/tests/test_fetch_script.py`

**Interfaces:**
- Produces: `manifest.json` `{"version", "url", "sha256", "dev": {"version", "url", "sha256"}}`;
  `fetch-dictionary.sh [--dev]` downloads the asset named in the manifest, checks SHA-256,
  gunzips it to `assets/dictionary/dictionary.sqlite`, and exits non-zero on mismatch;
  `publish-dictionary.sh <version>` creates GitHub release `dictionary-v<version>` with the
  two `.gz` files, `report.json` and `LICENSE-DATA.md`, then rewrites the manifest.

- [ ] **Step 1: Write the failing tests** (manifest pointing at a local HTTP fixture):
  `test_fetch_verifies_checksum` (correct file → exit 0 and `dictionary.sqlite` exists),
  `test_fetch_rejects_bad_checksum` (exit non-zero, no file left).
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** both scripts and `LICENSE-DATA.md` (CC BY-SA 4.0 notice plus
  each source's attribution from `sources.json`).
- [ ] **Step 4: Run** → PASS.
- [ ] **Step 5: Commit** `build(dictionary): publish and fetch the dictionary release`.

### Task 15: First real build and release

**Files:** none new (outputs are release assets and the manifest).

- [ ] **Step 1: Open the network** the run needs: kaikki.org, dumps.wikimedia.org (if Task 2
  chose the dump), en-word.net, github.com, downloads.tatoeba.org (exact hosts from
  Task 2). In a cloud session, propose the allowlist change; otherwise run on the owner's
  machine.
- [ ] **Step 2: Run** `python -m dilibook_dict download` → `cache/sources.json` lists all six
  sources with sizes and checksums.
- [ ] **Step 3: Run** `python -m dilibook_dict build --data-version <today>.1` and
  `build --limit 500 --data-version <today>.1` → both `.gz` files and `report.json`;
  headwords ≥ 30,000.
- [ ] **Step 4: Run** `python -m dilibook_dict chunks` → `work/chunks/0001.json …`; commit
  the chunk files and fill Task 9's worked examples from chunk 0001 (`bank`, `run`,
  `light` or the nearest real entries).
- [ ] **Step 5: Publish** with `scripts/publish-dictionary.sh <today>.1` (if this session
  cannot create releases, hand the command to the owner), commit the manifest, and check
  `scripts/fetch-dictionary.sh` downloads and verifies it.
- [ ] **Step 6: Report to the owner**: headwords, `senses_with_vi_pct`,
  `entries_with_any_vi_pct`, the report page, and the open question from spec §9 (run AI
  on the ~1,000–2,000 most frequent words before launch?).
- [ ] **Step 7: Commit** `chore(dictionary): publish dictionary v<today>.1`.
