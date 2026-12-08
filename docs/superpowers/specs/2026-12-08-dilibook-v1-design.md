# Dilibook v1 — design

Status: draft for the owner's approval · 2026-12-08

## 1. Intent

Dilibook is an English dictionary for **Vietnamese learners of English**. They want two
things from every lookup:

- an accurate **Vietnamese meaning**, to grasp the word quickly, and
- a clear **English–English definition**, to understand what the word really means (its
  nuance and use), which a translation alone loses.

Today they look words up on the Cambridge Dictionary website, which is slow at the moment
they need it: while reading the news or watching a film they have to open a browser, find
the page, wait for it to load and pass a human-verification check. Saving a word and
reviewing it later is awkward or impossible.

Dilibook wins by being **instant** (offline, opens straight into search, lookup from other
apps) and by **keeping** the words a learner looks up (save, then review with spaced
repetition and short games). It earns money from a **subscription** on the learning side;
looking words up stays free.

## 2. Goals, non-goals, anti-goals

**Goals (v1)**

1. A lookup takes 1–2 seconds from intent to answer, with no network.
2. Every sense shows the English definition with its Vietnamese meaning underneath.
3. A word met in another app can be looked up without retyping it (Android text
   selection).
4. Every lookup is kept in history; one tap saves a sense for review.
5. Saved senses come back for review on a spaced-repetition schedule, through three games.
6. A Pro subscription unlocks unlimited review and all games.

**Non-goals (v1)** — may come later, not built now

- More games than the three below; curated lists (IELTS, TOEIC, topics); pronunciation
  practice; streak systems beyond a simple daily count; social features.
- Accounts and sync across devices (planned for v1.1 as a Pro perk; v1 data is designed for
  it).
- Online data updates without an app release (planned; v1 data is versioned for it).
- "Explain this word in my sentence" with AI (candidate Pro feature, later).
- iOS release (Android launches first; the code stays cross-platform so iOS can follow,
  with its share extension). Tablets, web, desktop.

**Anti-goals** — would make v1 a failure even if it works

- Lookup that is slow, needs the network, or shows ads.
- Lookup or the Vietnamese meaning behind the paywall.
- Vietnamese translations presented as authoritative when the pipeline was unsure of them.
- Content copied from Cambridge, Oxford or any other commercial dictionary.

## 3. Constraints

- **Licences.** The data combines CC BY-SA, CC BY and attribution-required sources (§5.1).
  The app must show attributions (an "About & licences" screen), and the generated
  dictionary database is a derivative of CC BY-SA data, so it is published under CC BY-SA
  4.0 (e.g. as a GitHub release asset with a licence file). The app's code stays private.
  Hồ Ngọc Đức's GPL dictionary is not used.
- **Platforms.** Android phones first, portrait (owner's decision); iOS follows later from
  the same code. Built from the existing Flutter 3.50 template
  (Riverpod, GetIt/Injectable, go_router, `material_ui`/`cupertino_ui`, the template's UI,
  colour, text-style, sizing and localisation rules in `CLAUDE.md`).
- **Flavors and Firebase.** `dev`/`staging`/`production` flavors with ids
  `com.dilibook.app.{dev,staging,prod}`, all on Firebase project `dilibook-flutter`.
- **CI.** The existing GitHub Actions (`ci.yml`, `distribute-staging.yml`) keep passing;
  the dictionary file is not committed to git (§5.5).
- **No ongoing server cost for lookup.** All dictionary data is on the device.

## 4. Approaches considered

### 4.1 Dictionary data source

| | Approach | Trade-off |
|---|---|---|
| A | Open data only (Wiktionary, WordNet, free EN–VI lists) | Free and offline, but uneven quality and rough Vietnamese |
| B | Licensed commercial API (Oxford, Collins…) | Best quality, but a monthly fee, usually online-only with caching limits, and almost no EN–VI |
| **C (chosen)** | **Open data as the backbone, enriched once by AI into learner definitions and per-sense Vietnamese, with an AI review pass** | Offline, one-off cost, controllable quality; needs a pipeline and has no human reviewer |

Chosen by the owner: C, because it is the only one that is fast, offline and gives a good
Vietnamese meaning per sense. The owner has no human reviewer, so a second AI pass reviews
the first and unsure senses are flagged "unreviewed" (§5.3).

### 4.2 What is paid

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | **Lookup free and ad-free; learning features paid** | Keeps the reason people come (fast lookup) intact; users see clearly what Pro buys |
| B | Free with ads, Pro removes ads | Revenue from non-payers, but ads bring back the friction the app exists to remove |
| C | Vietnamese meaning paid | Works against the core need of the target user |

Chosen by the owner: A, with the free limit of 20 card reviews a day and one game.

### 4.3 Getting the dictionary onto the device

| | Approach | Trade-off |
|---|---|---|
| **1 (chosen)** | **Bundle the whole database in the app** | Works offline from the first launch, simplest; app is ~30–50 MB larger (estimate) and a data fix needs an app release |
| 2 | Bundle a core of ~10k words, download the rest on first launch | Smaller install and data updates without a release; more code (download, resume, versioning) and incomplete lookups until the download ends |
| 3 | Look up through a server | Rejected: needs the network, slower, server cost |

Chosen by the owner: 1, with a data version recorded so v1.x can move to 2.

## 5. Part 1 — the dictionary pipeline

A Python tool that runs once (and again whenever the data is improved) and produces one
SQLite file. It lives in `tools/dictionary_pipeline/` in this repository.

### 5.1 Sources

| Need | Source | Licence |
|---|---|---|
| Headwords, senses, IPA (UK/US), parts of speech, inflected forms, examples, Vietnamese translation tables | English Wiktionary via the kaikki.org wiktextract JSONL | CC BY-SA |
| Synonyms, antonyms, sense relations | Open English WordNet 2025 | CC BY 4.0 |
| CEFR level A1–B2 / C1–C2 | CEFR-J Vocabulary Profile 1.5 + Octanove Vocabulary Profile (`olp-en-cefrj`) | free with citation / CC BY-SA 4.0 |
| Real EN–VI example sentence pairs | Tatoeba export (eng↔vie) | CC BY 2.0 FR |
| Word frequency (incl. film subtitles) | wordfreq | CC BY-SA 4.0 (data) |

Each source's exact version, download date and licence are recorded in the database's
`meta` table and on the About & licences screen.

### 5.2 Stages

1. **Download** the sources into a cache (not committed).
2. **Select headwords**: the ~30,000 most frequent English lemmas by wordfreq that have a
   Wiktionary entry, plus every word in the CEFR lists. Multi-word expressions and phrasal
   verbs that Wiktionary lists under these words are kept.
3. **Merge** per headword: Wiktionary senses, IPA, forms, examples and translation tables;
   WordNet relations; CEFR level; frequency rank; Tatoeba sentences that contain the word.
4. **Enrich with AI** (one request per headword, batched): given the merged data, return
   for each kept sense a learner definition in plain English (Cambridge-learner style,
   written fresh, never copied), a short guideword (e.g. "money", "river"), a CEFR level
   when the lists have none, the Vietnamese meaning for that sense, and up to two examples
   with Vietnamese translations (reuse Wiktionary/Tatoeba examples where they fit, write new
   ones otherwise). Rare, archaic and highly technical senses are dropped; at most ~6 senses
   per part of speech. Output is structured JSON against a fixed schema.
5. **Review with AI** (second request per headword, batched): a separate prompt checks each
   sense's definition and Vietnamese meaning against the source data and returns
   `ok` or `doubtful` with a one-line reason. `doubtful` senses get `reviewed = 0`.
6. **Build** the SQLite database (§5.4) with an FTS5 search index and the forms table.
7. **Report**: counts, share of `doubtful` senses, a random sample of 100 entries as an HTML
   page for spot checks.

The pipeline can run on a **sample of ~500 headwords** first (common, polysemous and
tricky words) so quality and prompts can be judged before the full run, and so the app can
be developed against the sample.

### 5.3 The "unreviewed" label

A sense whose review came back `doubtful` shows a small, quiet "chưa duyệt" label next to its
Vietnamese meaning, so the learner leans on the English definition there. It is not hidden.

### 5.4 Database schema (dictionary, read-only)

```
meta(key TEXT PRIMARY KEY, value TEXT)            -- data_version, built_at, sources+licences
entries(id INTEGER PK, headword TEXT, pos TEXT, ipa_uk TEXT, ipa_us TEXT,
        cefr TEXT, freq_rank INTEGER)
senses(id INTEGER PK, entry_id INTEGER, ord INTEGER, guideword TEXT,
       definition_en TEXT, meaning_vi TEXT, cefr TEXT, reviewed INTEGER)
examples(id INTEGER PK, sense_id INTEGER, ord INTEGER, text_en TEXT, text_vi TEXT,
         source TEXT)                              -- wiktionary | tatoeba | generated
relations(sense_id INTEGER, kind TEXT, word TEXT)  -- synonym | antonym
forms(form TEXT, entry_id INTEGER)                 -- went -> go, children -> child
search(headword, meaning_vi)                       -- FTS5, prefix + Vietnamese search
```

Sense ids are stable across rebuilds (derived from headword + pos + guideword) so saved
senses survive a data update.

### 5.5 Delivery

The database is published as a **GitHub release asset** (`dictionary-v<version>.sqlite.gz`,
CC BY-SA 4.0 licence file alongside). A small manifest in the repo
(`assets/dictionary/manifest.json`: version, URL, SHA-256) says which one the app uses. A
script (`scripts/fetch-dictionary.sh`) downloads and verifies it into `assets/dictionary/`
(git-ignored); CI and developers run it before building. On first launch the app copies the
asset to its documents folder and opens it read-only.

### 5.6 AI cost (one-off, estimate)

~30,000 headwords, enrichment ~2k input / ~1.2k output tokens each, review ~3k / ~0.3k,
through the Batch API (50% off), with prompt caching on the fixed instructions:

| Model for both passes | Estimated total |
|---|---|
| Claude Opus 5.5 | ~US$900 |
| Claude Sonnet 5.5 | ~US$450 |
| Claude Haiku 5.5 | ~US$25 |

The pipeline calls the Claude API with the owner's Anthropic account (run locally; the key
never goes into the app or the repo). The 500-word sample costs a few dollars on any model and is used to compare quality before
choosing. The owner picks the model and budget (open question §9).

## 6. Part 2 — the app (v1)

### 6.1 Screens and flows

```
[Search] ── tap result ──> [Entry] ── ☆ a sense ──> saved
   │                          │
   ├─ tab: [Saved]            └─ 🔊 UK / US
   ├─ tab: [Review] ──> [Session: game cards] ──> [Session summary]
   └─ tab: [Settings] ──> Pro / Vietnamese on-off / default accent / About & licences
Other app: select text → "Dilibook" (Android) ──> [Entry sheet]
```

**Search (home tab).** Opens focused with the keyboard up. Results update as the user
types: exact and prefix matches first, then inflected forms (`went` → *go*), then fuzzy
matches for typos, then Vietnamese matches (typing `ngân hàng` finds *bank*). Ordered by
frequency. Empty query shows recent lookups.

**Entry.** Headword, IPA UK/US with play buttons, part of speech, CEFR. Senses in order,
each: guideword, English definition, Vietnamese meaning below (with "chưa duyệt" when
`reviewed = 0`), examples with their Vietnamese translations, synonyms as tappable links, and
a star to save that sense. Opening an entry adds it to history.

**Lookup from other apps.**
- Android: an activity registered for `ACTION_PROCESS_TEXT` ("Dilibook" in the text
  selection menu) that opens the entry in a sheet over the other app, without leaving it.
- iOS (later, with the iOS release): a share extension that opens the app at the entry
  through a deep link `dilibook://lookup?q=…`.
- The selected text is normalised (trim, lower-case, strip punctuation; first word if
  several) and looked up through the forms table; no match falls back to the search screen
  with the text filled in.

**Saved.** History (most recent first, de-duplicated) and saved senses, each with its due
date. Unsave by swiping; unsaving soft-deletes the sense and its card (review history is
kept), and saving it again restores the card where it was.

**Review.** A daily session: due cards first, then up to N new saved senses (default 10).
Games (§6.3) chosen per card. Ends with a summary: cards done, accuracy, next due time.
Free users stop at 20 cards a day with a paywall prompt (§6.4). The 20 counts every card
answered that day, new or due, and resets at local midnight.

**Settings.** Pro status and paywall, show Vietnamese on/off (on by default), default
accent UK/US, daily new-card count, About & licences, version. Turning Vietnamese off hides
the Vietnamese meanings and example translations on the entry and in games; Vietnamese
search keeps working.

UI language: Vietnamese and English (replace the template's Arabic ARB with Vietnamese;
Vietnamese is the default on Vietnamese devices). Builder's call: follow the template theme
and widgets; a visual design pass can come later without changing the structure.

### 6.2 Pronunciation

`flutter_tts` with `en-GB` and `en-US` voices, offline where the device has them. If a voice
is missing, the button for it is hidden and the other accent plays.

### 6.3 Spaced repetition and games

- **Card** = one saved sense. Scheduler: **FSRS** (the `fsrs` Dart package or an equivalent
  port), storing stability, difficulty, due, reps, lapses, state.
- **Games in v1**
  1. **Flashcard** — headword (+ audio) on the front; definition, Vietnamese and example on
     the back; the user rates Again / Hard / Good / Easy. Free.
  2. **Meaning quiz** — the headword with four guideword+definition options (or the reverse).
     Distractors: same part of speech, similar CEFR, never a synonym of the answer. Pro.
  3. **Fill the gap** — an example with the word blanked; pick from four, or type it for
     mature cards. Pro.
- Game results map to ratings: correct → Good, correct after a hint or slow → Hard,
  wrong → Again.
- Choosing a game for a Pro user: new/learning cards get the quiz; review cards alternate
  fill-the-gap and flashcard. Free users always get the flashcard.

### 6.4 Subscription

- **RevenueCat** with Google Play subscriptions (App Store added with the iOS release). One entitlement, `pro`.
  Products: monthly and yearly, yearly with a 7-day free trial. Starting prices to test:
  49–79k VND/month, 299–499k VND/year (set in the stores, not in code).
- **Free:** all lookup features, saving without limit, history, 20 card reviews a day,
  flashcard only. **Pro:** unlimited reviews, all three games (later: sync, curated lists).
- Paywall screen: what Pro adds, the two plans, restore purchases, terms and privacy links.
  Shown from Settings, when the daily free limit is reached, and when a free user taps a Pro
  game. Never shown on search or entry.
- Terms of use and privacy policy are static pages on Firebase Hosting (project
  `dilibook-flutter`), linked from the paywall and Settings (builder's call).
- Purchases are tied to the store account, so no app account is needed; restore works on a
  new device.
- The RevenueCat API keys go in `.env.*` (`REVENUECAT_GOOGLE_KEY`, `REVENUECAT_APPLE_KEY`)
  and into the CI env steps.

### 6.5 User data (local)

A separate SQLite database (drift) for user data, never mixed with the read-only
dictionary:

```
history(id TEXT PK, entry_id INTEGER, looked_up_at, updated_at)
saved_senses(id TEXT PK, sense_id INTEGER, saved_at, deleted INTEGER, updated_at)
cards(id TEXT PK, sense_id INTEGER, stability, difficulty, due, reps, lapses, state,
      updated_at)
review_logs(id TEXT PK, card_id TEXT, rating, game, reviewed_at)
daily_counters(day TEXT PK, reviews INTEGER)
```

UUID keys, `updated_at` and soft deletes make v1.1 sync possible without a migration.

### 6.6 Code layout

Feature folders per the template (`lib/features/<feature>/data|presentation`):
`search`, `entry`, `saved`, `review`, `subscription`, `settings`. The dictionary database
is a repository in `lib/core/dictionary/` (read-only queries); user data in
`lib/core/user_data/`. The template's sample `authentication` feature, login page and
REST/Dio sample code are removed. `.agents/CONTEXT.md` is updated with the new features.

### 6.7 Analytics and crashes

Firebase Crashlytics, and Firebase Analytics events for the funnel only: `lookup`
(source: search / selection / share), `save_sense`, `review_session_done`, `paywall_view`
(trigger), `purchase`. No text of what users look up is sent. Builder's call.

## 7. Order of work

1. Pipeline on the 500-word sample → owner looks at the report → choose the model.
2. App: dictionary repository + search + entry against the sample database.
3. App: history, saved senses, lookup from other apps.
4. App: review (FSRS + three games), daily limit.
5. App: RevenueCat, paywall, settings, About & licences.
6. Full pipeline run → release asset → app builds with the full database.
7. Google Play listing and release (internal testing first via `distribute-staging.yml`).

## 8. Left to the builder

- Prompt wording, JSON schemas and batching details of the AI passes (within §5.2–5.3).
- Fuzzy-search technique (e.g. trigram table or edit distance over a candidate set) as long
  as results appear within ~100 ms on a mid-range phone.
- Exact layouts, as long as they follow the template's widget, colour, text and sizing
  rules.
- Package choices beyond those named here.

## 9. Open questions for the owner

1. Which model and budget for the AI passes (§5.6), after seeing the 500-word sample?
2. Final prices and whether to offer a lifetime plan (needed only before the Play listing).

Decided: Android first (§3).
