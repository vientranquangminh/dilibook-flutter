# Vocabulary practice: research and proposal

How Dilibook helps users keep the words they look up. This is a proposal to discuss, not a
spec yet.

## 1. What makes vocabulary stick

Ideas from learning research that the games should build on:

| Principle | What it means for the app |
|---|---|
| **Retrieval practice** | Ask users to recall the word or its meaning before showing it. Recall beats rereading. |
| **Spaced repetition** | Review each word just before it would be forgotten, with gaps that grow (1 d → 3 d → 1 w → …). |
| **Recognition → recall** | Start easy (pick from 4 options), then harder (type the word, say it). Move a word up a level once it is answered correctly. |
| **Context** | Practise with the dictionary's example sentences, not only the bare word. |
| **Several channels** | Meaning, spelling, pronunciation, collocations and word forms are separate skills that each need practice. |
| **Short sessions** | 3–5 minute sessions with a clear end ("12 words, done") build a daily habit. |

## 2. Where practice words come from

- **Lookup history**: every word looked up goes into "Recent" automatically.
- **Saved words / word lists**: the user saves a word (or one specific sense of it) to a list.
  Practise **senses, not headwords**: "bank (money)" and "bank (river)" are separate cards.
- **Curated lists**: CEFR levels (A1–C2), topics (travel, business), IELTS/TOEIC lists.
- **Word of the day**.

## 3. Mini-games

Each game trains one skill. "Level" says whether the user only has to recognise the answer or
recall it.

| # | Game | How it works | Skill | Level | Data needed |
|---|---|---|---|---|---|
| 1 | **Flashcards** | Word on the front; definition, example and audio on the back. User rates *Again / Hard / Good / Easy*. | Meaning | Recall (self-rated) | Definition, example, IPA, audio |
| 2 | **Meaning quiz** | A word with 4 definitions to choose from (or the reverse: a definition with 4 words). | Meaning | Recognition | Definitions + distractors |
| 3 | **Fill the gap** | An example sentence with the word blanked out; choose or type it. | Usage in context | Recognition → recall | Examples, word forms |
| 4 | **Listen & spell** | Play the audio (UK/US); the user types the word. | Spelling, listening | Recall | Audio, headword |
| 5 | **Match pairs** | 5 words and 5 definitions (or EN↔VI translations); tap to match them before the timer runs out. | Meaning, speed | Recognition | Definitions / translations |
| 6 | **Word scramble** | Rebuild the word from shuffled letters, with the definition as the hint. | Spelling | Partial recall | Headword, definition |
| 7 | **Collocation pick** | "make / do / take ___ a decision": choose the natural combination. | Collocation | Recognition | Collocation data |
| 8 | **Word forms** | "decide → noun?": type *decision*. | Morphology | Recall | Word family |
| 9 | **Say it** | Show the word; the user says it and on-device speech recognition checks it. | Pronunciation | Recall | IPA, audio |
| 10 | **Synonym/antonym sort** | Drag words into "similar" and "opposite" boxes. | Lexical links | Recognition | Thesaurus data |
| 11 | **EN→VI / VI→EN** | Show the Vietnamese meaning; the user picks or types the English word. Shown only when translation is turned on. | Translation | Both | Vietnamese translation |

### Picking distractors

Wrong options decide how hard a quiz is. Pick them from the same part of speech and a
similar CEFR level, preferably from the user's own list. Never use a synonym that would also
be correct.

## 4. Scheduling (spaced repetition)

- Use **FSRS** (Free Spaced Repetition Scheduler, the open algorithm Anki now uses) rather
  than SM-2: it needs fewer reviews to keep the same recall rate. Dart ports exist (e.g. the
  `fsrs` package); otherwise the algorithm is small enough to implement.
- Each card (one sense of a word) stores: `stability`, `difficulty`, `due`, `lapses`,
  `reps`, `state` (new / learning / review / relearning) and the last game it was shown in.
- Every game result counts as a review: correct → *Good*, correct but slow or with a hint →
  *Hard*, wrong → *Again*. Flashcards use the user's own rating.
- Choosing the game: new and learning cards get recognition games (2, 5, 6); mature cards get
  recall games (3, 4, 8, 9). This gives the easy-to-hard progression from §1.
- Daily session: due reviews first, then up to N new cards (default 10; adjustable in
  settings).

## 5. Motivation without gimmicks

- Daily streak with **streak freezes** (a missed day doesn't reset it).
- A daily goal (e.g. 20 reviews or 5 minutes) and a progress ring.
- A summary at the end of each session: words learned, accuracy, the next due time.
- A "Mastered" count for each word list, and a heat-map calendar.
- A gentle local notification when reviews are due; never more than one a day.

## 6. Data and sync

- Store cards and review logs locally (e.g. Drift/SQLite) so practice works offline.
- Sync to Firestore under `users/{uid}/cards` and `users/{uid}/reviewLogs` once sign-in
  exists. FSRS can later be tuned to each user from their review logs.

## 7. Suggested rollout

| Phase | Scope |
|---|---|
| **MVP** | Save word/sense to lists, Flashcards (1), Meaning quiz (2), Fill the gap (3), FSRS scheduling, daily session, streak. |
| **v1.1** | Listen & spell (4), Match pairs (5), Word scramble (6), session summary, reminders. |
| **v1.2** | EN↔VI game (11), Word forms (8), Collocations (7), curated CEFR/IELTS lists. |
| **Later** | Say it (9), Synonym sort (10), FSRS tuned per user, cloud sync across devices. |

The MVP games need only data that every dictionary entry already has: definition, example,
IPA and audio. Collocations, word families and the thesaurus come later, once the dictionary
data source is chosen.

## 8. Open questions

- Dictionary data source and licence (definitions, examples, audio, Vietnamese translations):
  this decides which games are possible.
- Is sign-in required for practice, or does it work anonymously with optional sync?
- Should games be free and some lists paid, or is everything free at launch?
