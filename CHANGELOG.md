# Changelog

## 0.5.0

Stemmer round 3: search-aligned metrics, rule provenance, four linguistic fixes. Stems
change for some words (below), so rebuild text-search indexes and `tsvector` columns made
with the earlier stemmer. The labeling web app is unchanged.

- Evaluation. `evaluate_score.py` adds token-weighted form consistency and over-stemming
  weighted by the less frequent lemma, and the composite score uses both (the old score is
  still reported as `score_v1`). 322 unrelated hr500k lemma pairs must never share a stem
  (`tests/test_guardrail.py`); 40 already-conflated pairs are tracked in
  `tests/data/guardrail_watch.tsv`. A second held-out corpus, ReLDI-NormTagNER-hr 3.0
  (tweets), is fetched by `scripts/fetch-reldi.sh` and scored with `--correct-forms`; it
  stays out of the repository.
- Rule structure. Across hr500k, ParlaMint-HR and ReLDI it changes the stems of 36 rare
  forms, mostly to their paradigm's stem (*kranovi* with *kran*, *ferrariju* with
  *ferrari*), and every score is equal or slightly better. Every rule carries its word class, and later steps read
  the class and the removed ending. One fleeting-a normalizer replaces 69 redundant v0.1
  transformations. The catch-all rules match their longest suffix first, and
  transformations match longest first in Python as in C. Dead rules and suffixes are gone.
- Stem changes: bare *-isan* participles lose the fleeting a (*napisan* -> *napis*, as
  *napisana*); *naj-* before a vowel stays (*najava* -> *najav*, not *av*); *video* is
  *vide*, as *videa*; *ubijen* is *ubi*, as *ubiti*.
- The PostgreSQL extension mirrors all of it; C and Python agree on all 438,813 corpus
  forms checked.

## 0.4.3

Rebuild for CVE-2026-111497 (Node2Shell). No app change; deployments need the new image.

- The web-assets build stage runs on `node:22.23.4-bookworm-slim` (pinned by digest), the first
  22.x with the Brotli decoder fix. Before, it ran on 22.16.0. CI's Playwright job moves to 22.23.4 too.

## 0.4.2

Security round 4 (F1). Web app only; no migration and no scoring change. Deployments need the new image.

- `POST /api/admin/scoring/runs/{id}/release` reads its body only after the curator check,
  like the imports. An anonymous or annotator request gets 401/403 without its body being
  parsed (before, a malformed body got 422 first). A malformed body from a curator is 422
  `invalid_release`; an empty body or JSON `null` still means "no `item_ids`".
- The 32 MiB body limit of the imports and the release applies only to requests with an
  `Authorization: Bearer` header; everything else is capped at 16 KiB.

## 0.4.1

Known-answer checks for every corpus, and corpus choice from the qualified level up.
Web app only; no migration and no scoring change. Deployments need the new image.

- Qualification items and unannounced known-answer checks of a kind are drawn from every
  published corpus with active gold of that kind, whichever corpus the other work comes
  from (`/api/corpora/{id}/next` or "Bilo koji korpus"). A corpus without gold, such as
  one made with `from-text` or from Wikipedia, now gets checks; the ordinary work stays in
  the chosen corpus. The keyed check rate counts a person's showings of the kind in every
  corpus. The trust scheduler is on for a kind once scoring is enabled or a published
  corpus has gold of the kind, and the live readiness that serving reads counts only the
  gold of published corpora.
- While a kind's knowledge check is served, a person below the qualified level for the
  kind (new, or no run yet) gets work only from "Bilo koji korpus": a chosen corpus answers
  403 `corpus_choice_locked`. `/api/me` reports `corpus_choice` per kind, and the UI keeps
  the selector on "Bilo koji korpus" with a line saying why. Qualified, established and the
  anchor choose freely; a quarantine does not lock (it stays silent). Without a served
  knowledge check nobody is locked. The person's own items stay reachable by corpus.
- The trust page "Kako radi pouzdanost" is version 2.1: checks may come from any published
  corpus, and corpus choice opens at the qualified level.

## 0.4.0

Candidates from raw Croatian text and Wikipedia dumps. Web app: candidate schema 2 and
migration 006 (lexicon provenance); no scoring change. Deployments need the new image.

- New `croatian-stemmer-labels from-text`: plain text files, directories, standard
  input or a MediaWiki XML dump (`.xml.bz2` streamed) become candidates in the existing
  JSONL format. A built-in wikitext cleaner handles templates, references, tables,
  links, files, categories, headings and lists; `--parser mwparserfromhell` is an
  option through the new `wiki` extra. Sentence splitting understands Croatian
  abbreviations and initials, and contexts with markup residue, addresses or URLs are
  dropped. Words are filtered to the Croatian alphabet, with stop words, rare forms
  (`--min-count`) and heuristically detected names skipped. Lemma and POS suggestions
  come from a lemmatised `--lexicon` (hr500k). Pairs come from `prepare`'s own sampling
  code; word items are spread over frequency bands. Strata are prefixed `text_`.
- Provenance: the corpus hash is the input's hash. For a dump the licence defaults to
  CC BY-SA 4.0, and each `word_ref` is a permanent link to the article revision. The web
  app already allows only CC BY-SA labels for such a source. `release` adds the
  Wikipedia attribution and the statement of changes to the dataset card when the
  source is a Wikimedia address.
- Lexicon provenance: `--lexicon-source-uri` and `--lexicon-license` are required and
  every row carries them (candidate schema 2). The web import stores them (migration
  006, `label_corpus.lexicon_uri`/`lexicon_license`, part of the corpus provenance), and
  publishing allows only a labels licence that both the source and the lexicon allow
  (`allowed()` takes the stricter, now in `croatian_stemmer.labeling.licenses`). `release`
  names the lexicon on the dataset card and refuses a labels licence either forbids.
- A MediaWiki dump is always CC BY-SA: any other `--license` is refused.
- The corpus id of a raw-text corpus covers the options that change its items (seed,
  sample sizes, `--min-count`, `--max-pages`, parser, format, lexicon hashes), so
  different runs over one file never share a corpus.
- `gold` refuses raw-text candidates: raw text has no ground truth.
- Documentation: downloading and checking the Croatian Wikipedia dump, the command,
  and the time and memory it takes on a laptop.

## 0.3.4

Known-answer coverage: the gold builder can now fill every `pair` and `lemma` pool the
readiness rules need, including the suggestion-wrong pool, from corpus truth, and says
when it cannot. Web app: gold-reserve items are served only as known-answer checks.
Migration 005 adds one column; no scoring change. Deployments need the new image (its
init container runs the migration).

- Why the hr500k gold had no suggestion-wrong items: `prepare` shows the corpus's own
  lemmas as suggestions, so an answer the corpus settles always agrees with them. The
  zero was structural, not a sampling accident.
- `prepare --gold-reserve N` adds N items per reserve stratum, built from forms the
  corpus settles: agreeing lemma items, and decoys that show a suggestion the corpus
  contradicts (a lemma decoy, a pair shown `same` whose lemmas differ, a pair shown
  `different` whose lemmas are equal). The ordinary sample is byte-identical with or
  without the reserve. `--supplement FILE` prepares only new items for a corpus that is
  already imported (same hash, source and licence; no occurrence reused); the existing
  web import adds them to the corpus.
- `gold` decides every candidate by corpus truth, whatever it suggests, takes
  `--wrong-suggestion N` (default 30) suggestion-wrong audit items per kind from the
  decoys, accepts several `--candidates` files and `--with` earlier gold files (never
  reused, counted in the coverage), and prints a coverage report per kind and pool
  against the readiness targets with a calibration hold-out margin (99.9 %). It exits 3
  when a `pair` or `lemma` pool is short (`--allow-short` to exit 0). `stem` is reported
  as expert-only: stem acceptability cannot be derived from lemma annotations. Output
  for the same inputs differs from 0.3.3 (the selection now also draws decoys).
- New `gold-check` command: validates gold files against their candidates as the web
  import would (fields, answers, unknown items, conflicting answers across files) and
  reports the coverage, exit 3 when short.
- Web: gold-reserve items are never in the normal queue, the expert and seed queues or
  the V1 order, and are left out of progress counts. Migration 005 adds
  `label_item_state.reserve`, set by the import from the stratum (and backfilled), so
  the queue reads a column rather than every item's payload.
- `release` leaves gold-reserve items out of `labels.tsv`, and `release-check` refuses
  one; recording a release (`POST .../release`) refuses them (409 `reserve_item`) and
  never discloses their gold.
- Private seeds: which items are gold or reserve must not be reproducible from the public
  corpus and documented commands. `gold --seed` and `prepare --reserve-secret` take a
  private seed of at least 16 characters, or draw one at random and print it only in the
  receipt. With a reserve, the ordinary sample is drawn from the secret too. Every item id
  has the same form, so an id does not tell a reserve item.
- No annotator response carries the import position (`ordinal`) any more: a supplement's
  items would be recognisable by it. "My items" pages by an opaque cursor in showing order.
  An annotator gets a reserve item's detail only once it was served to them.
- `gold --with` counts each earlier item once, refuses two answers for one item, and its
  coverage is labelled an upper bound unless `--live` gives the site's active pools (JSON
  of `/api/admin/overview` or `/api/admin/gold`), which `gold-check` also takes.
- `prepare --supplement` defaults to no ordinary items and drops any that would reuse an
  occurrence of the earlier file.
- The overview counts reserve items apart from open work ("provjere u pričuvi"), and
  `/api/next` orders corpora by their real work.
- Bulk retire: "Povuci sve s popisa" under "Zlatni primjeri" (`POST /api/admin/gold/retire`)
  takes a file of item ids and a reason and retires every listed active known-answer item
  in one transaction, with a `gold.retired` event per item as the single retire writes. It
  reports retired, already retired, out of use and unknown counts, is idempotent, and
  refuses ids from several corpora unless the corpus is named.
- Migration 005's downgrade refuses while reserve items are active
  (`LABELING_MIGRATION_RETIRE_RESERVE=true` retires them first), and the app refuses to
  start on a schema revision it does not know. The rollback procedure is in
  docs/labeling-web.md.

## 0.3.3

Labeling web app: privacy notice 1.4 and DPIA 2.1. No schema or scoring change.
Deployments must set `LABELING_PRIVACY_VERSION=1.4` with this release; everyone
accepts again before their next answer. People who accepted 1.3 stay in the
profiling cohort.

- Privacy notice 1.4 (hr/en) lists recipients by category and adds IT service
  providers that help develop, operate and support the service, including
  AI-assisted development and operations tools, as processors: only for those
  purposes, on instructions, no training on the data, only what a task needs, and
  no tool decides anything about a participant. The transfers section gives their
  safeguard (an adequacy decision, such as the EU-U.S. Data Privacy Framework for a
  certified provider, or the standard contractual clauses, Art. 46(2)(c)) and how to
  get a copy. It now states the erasure list: the sign-in account identifier and
  request date kept outside the database for 60 days so that erasures can be
  re-applied after a backup restore. Data categories are described by kind rather
  than field, and role-specific wording (the trusted list) is generalised to roles
  the controller gives.
- The DPIA (`docs/labeling-dpia.md`, version 2.1) describes data by category
  (contributions, usage data, derived data, administration records, role lists,
  erasure records) and states that new task types, fields, signals or derived values
  within them do not reopen it. It adds the IT service provider category with its
  conditions, a balancing test, the risk and its accepted residual, the transfer
  safeguards and the erasure list's retention and legal basis. Single-curator and
  single-expert wording is generalised to people the controller authorises. Section
  7: adding a provider within an existing recipient category does not reopen the
  assessment; a new category, a new kind of transfer, or any use of a language
  model to decide about participants does. The conclusion is unchanged. Still a
  draft for the controller's sign-off.
- `docs/labeling-web.md` gains the operator rules for IT service providers;
  `docs/trust.md` lists the erasure list among the stores.

## 0.3.2

Labeling web app: documentation only. No code, schema or scoring change.

- The DPIA (`docs/labeling-dpia.md`, version 2.0) is rewritten at the level of
  GDPR Art. 35(7): purposes, data, recipients, legal bases, the retention periods
  the privacy notice promises, the logic of trust scoring in plain words, the two
  balancing tests, risks and safeguards, and the conclusion (no prior consultation
  needed), unchanged. It no longer quotes thresholds, parameter names or endpoint
  behaviour, so tuning does not invalidate it. A new section lists the changes
  that require revisiting it; code changes, parameter tuning and formula changes
  within the described logic do not, and are recorded in `docs/trust.md` and here.
  It is a draft for the controller's sign-off.
- `docs/trust.md` gains "What a person sees" (card bands and rounding, the export's
  trust section) and "Data-protection details" (where each category of personal
  data is stored, retention mechanics, the release-inference example, security
  facts), so nothing removed from the DPIA is lost. The peer-cap formula is
  written with its parameters (ρ, f) instead of the default 12.
- The public trust page "Kako radi pouzdanost" is version 2.0 (Croatian and
  English): it keeps what a participant needs (what affects their weight, the
  silent review pause of at most 14 days, that nothing is published per person,
  what "My data" shows) and links `docs/trust.md` for the current values instead of
  quoting them. The page is information outside the consent gate, so nobody is
  asked to accept again and no deployment setting changes.

## 0.3.1

Labeling web app: two-vote resolution and Prometheus metrics. Scoring stays as
the curator left it.

- Two votes resolve, and both must carry evidence for the answer. The `new`
  tier's weight ceiling is 0.78 (was 0.75), so two agreeing votes, one from an
  `established` annotator and one from a `new` one who has shown some accuracy,
  meet the 0.95 rule (decision: an item needs two votes). At the promotion floor
  (θ = 31/36) the pair gives 0.9565 (0.9490 before). The new
  `resolve_vote_min_theta` (0.70) counts towards the two votes only votes for the
  winning answer whose author's θ is at least 0.70: up to 0.3.0 an estimated class
  prior could lift one established vote above 0.95 and any second vote (weight 0,
  θ 0.6, a fresh account at 4/6, even a dissent) then resolved the item. Two `new`
  votes, one vote and one anchor vote still never resolve; two anchors agreeing
  still do; items stay `provisional` until their calibration cell passes. Past
  runs replay under the rule they ran with. The `qualified` ceiling stays 0.80.
  The trust page (1.1), the maintainers' model description and the DPIA say so.
- Migration 004 moves stored parameters that still equal the 0.3.0 defaults (and
  that nobody changed) to the 0.3.1 defaults; other stored parameters only gain
  `resolve_vote_min_theta` = 0.70. Each change appends a `params.changed` event like
  the dashboard's. No schema change; its downgrade restores what 0.3.0 can read. A
  parameter change draws new calibration sets at the next run.
- Metrics. `LABELING_METRICS_PORT` opens a second listener that serves only
  `GET /metrics` (Prometheus text format, standard library only): scoring on/off,
  runs by outcome, runs in progress, last run and last success, seconds since
  the last success while scoring is on, background job successes and failures
  (retention, unconsented expiry), pending erasure requests and the age of the
  oldest, quarantined people. The app's own port never serves it. Aggregates
  only. See docs/labeling-web.md, "Metrics".

## 0.3.0

Labeling web app: the trust system (version 2 of the labeling design). Deploy with
a pre-deploy database backup: migration 003 is forward-only (rollback is the
previous image plus a restore). Scoring is off after the migration; nobody is
profiled until the curator turns it on, which should follow reading the DPIA
(`docs/labeling-dpia.md`).

- Journals and runs. One journal sequence orders judgments, consents, admin
  events, trust events and item membership; a scoring run is a pure function
  of the journals up to a commit-safe watermark and its parameters, published
  only if no moderation event arrived meanwhile (otherwise it is superseded and
  rerun), and replayable offline from its restricted bundle
  (`croatian-stemmer-labels score --bundle`).
- The model. One-coin Dawid-Skene posteriors per item; per person and task kind
  an accuracy with gold-only promotion (`new`, `qualified`, `established`,
  `anchor`), weight ceilings, capped peer evidence and a calibration gate per
  kind and cell: items that meet the 0.95 rule stay `provisional` until 30
  sampled reference items show the rule holds there. One anchor answer never
  resolves an item alone; the owner's answer on a checked item is final.
- Gold. `croatian-stemmer-labels gold` builds bootstrap gold where the corpus is
  unambiguous; the curator imports it, sets, retires, retracts and discloses
  gold in the dashboard; the anchors' seed answers become consensus gold.
  Gold is invisible to annotators.
- Scheduling and admission. The announced knowledge check (first 12 items of a
  kind, without the suggestion), unannounced known-answer checks at a keyed
  rate, 20 % of pair and lemma showings without the suggestion, the experts'
  queues, and per-item budgets (5 low, 3 expert) applied at answer time. Answers
  need an item served by `/next` (409 `not_assigned`); annotator responses no
  longer carry word refs, the sampling stratum or the algorithm hash.
- Abuse resistance. Signals (fast, straight, accuracy, copy, review loss, burst)
  quarantine an account automatically at two hard flags; the quarantine is
  silent to the person, visible in their export, reviewed by the curator within
  14 days and lifted by the next run if nobody decides. Blocking stays a
  person's decision with a reason.
- Trusted list. Managed in the dashboard; a verified email on it makes the
  account an anchor; removal or erasure revokes it retroactively.
- People's view. "Moji podaci" shows a reliability card (tier and band per
  kind); the self-service export gains the complete trust section.
- Curator dashboard in tabs: overview and readiness, contributors, quarantine
  review, gold, disputed items (adjudicate, ambiguous, reopen), trusted
  addresses, scoring (runs, calibration, pins, bundles, agreement, parameters).
- Exports and releases. `resolved.tsv` and `resolved.jsonl` per run; public
  releases (`croatian-stemmer-labels release` and `release-check`) contain
  aggregate labels only, from items with at least three crowd voters and no
  pivotal one, and are published as GitHub release assets only.
- Data protection. Privacy notice 1.3 (hr/en) describes the profiling;
  everyone is asked to accept again. New public page "Kako radi pouzdanost"
  (`/legal/trust.hr`, `/legal/trust.en`, version 1.0, not part of the gate).
  Only people who accepted 1.3 are scored. Erasure also revokes anchors,
  deletes trusted-list identity, retracts consensus gold the person supported,
  deletes their scores and redacts their events. A daily retention job removes
  scores and computed item results 30 days after their run, answer timing after
  90 days and unanswered showings after 30 days. The DPIA is in
  `docs/labeling-dpia.md`; the model is described in `docs/trust.md`.
- New settings: `LABELING_SCORING_INTERVAL` (default 600 s),
  `LABELING_SCORING_RUN_TIMEOUT` (120 s), `LABELING_SCORING_MAX_JUDGMENTS`
  (2,000,000), each checked at startup. Deployments must set
  `LABELING_PRIVACY_VERSION=1.3`.

## 0.2.3

Labeling web app follow-ups to 0.2.2. Deploy with a pre-deploy database backup:
migration 002a is forward-only (rollback is the previous image plus a restore).

- Separate participation consent and age 18. New document, the participation
  statement 1.0 (hr/en): what is recorded, that the public receives only
  aggregated labels, how to withdraw, and what erasure keeps. The gate now links
  the privacy notice as information and has three unticked checkboxes: terms,
  participation statement, "I am at least 18". Consent rows record
  `age_threshold = 18`; a request for 16 is refused. Documents: privacy notice
  1.2, terms 1.1 (18+), participation statement 1.0. New setting
  `LABELING_PARTICIPATION_VERSION` (default `1.0`, checked against the shipped
  document at startup like the others). Deployments must set
  `LABELING_PRIVACY_VERSION=1.2`, `LABELING_TERMS_VERSION=1.1` and
  `LABELING_PARTICIPATION_VERSION=1.0`; everyone is asked to accept again.
- Profiles that never accept the gate are erased 30 days after the first
  sign-in by a daily background task, through the erasure path, which queues
  the Keycloak user for the curator. Signing in again before that deletion shows
  a notice worded for this case.
- The erasure request keeps only the Keycloak user id (`keycloak_user_id`, the
  token's `sub`) instead of username and email; the curator's list shows that
  id and completion still clears it.
- Erasure keeps the answers under a new random identifier: the person's
  judgments and consents move to a fresh erased annotator with new row ids,
  day-level timestamps and no timing, and nothing records the old-to-new link.
  A blocked or set-aside person's answers and consents are deleted instead.
  The append-only triggers allow exactly this move and the deletion of an
  erased annotator's rows.
- Erasure-safe profile refresh: the periodic email refresh no longer writes the
  email back onto a profile erased meanwhile (the request gets 409
  `erasure_pending`), and consent, `/next` and `/answer` refuse to write for a
  profile erased after the request was authenticated. Migration 002a clears any
  email such a race left and forbids emails on erased rows.

## 0.2.2

- Privacy notice 1.1 (hr/en): states that the profile (sign-in account
  identifier and verified email) is created at first sign-in, before
  acceptance, on the basis of Article 6(1)(b), records nothing else until
  acceptance, and is kept until erased even if the person never accepts.
  Deployments must set `LABELING_PRIVACY_VERSION=1.1` with this release;
  everyone is asked to accept again.

## 0.2.1

Labeling web app fixes from the first live sign-in.

- Croatian is the default language for every visitor; English only with
  `?lang=en`, which the language switch now writes to the address so a reload
  keeps it.
- Reloading the page no longer signs you out. After sign-in the tab keeps a
  token-free `labeling-signed-in` marker in sessionStorage; on reload the page
  asks Keycloak for the existing session (`prompt=none`) and comes straight
  back. The cookies and storage notice is now version 1.1 and lists it.

## 0.2.0

The labeling web app becomes a public, multi-user site. The stemmer and the
offline `croatian-stemmer-labels` tools are unchanged.

- Shared corpora: a curator (Keycloak group `curator`) imports candidates and
  publishes a corpus under a labels licence compatible with the source licence;
  annotators label published corpora through `/next`. Per-annotator revisions;
  people never block each other.
- Anyone with an account in the realm can take part with
  `LABELING_ANNOTATOR_POLICY=open` (`group`, the default, keeps the role check).
  `LABELING_OIDC_IDP_HINT` sends the sign-in button straight to an identity
  provider such as Google.
- Provenance on every judgment: pseudonymous annotator id, server time, item
  revision, UI version, source and time taken. Database triggers keep the
  judgment, consent and admin journals append-only.
- Privacy notice, terms of participation and licence, and a storage notice, in
  Croatian and English (drafts for review), with a consent gate and age 16+
  confirmation. Self-service JSON export and erasure. New required settings:
  `LABELING_CONTROLLER_NAME`, `LABELING_CONTROLLER_EMAIL`,
  `LABELING_HOSTING_SUMMARY`, `LABELING_EDGE_LOG_RETENTION`,
  `LABELING_BACKUP_RETENTION`.
- Curator panel: import, publish, exports (TSV schema v1 and JSONL), annotator
  status (quarantine, block), a kill switch, and erasure completion.
- Rate limits and a daily cap per annotator; `LABELING_READ_ONLY`.
- The interface is Croatian with an English version, keyboard shortcuts, and
  annotation guidelines.
- Migration 002 replaces the 0.1 tables and refuses to run while judgments exist
  unless `LABELING_MIGRATION_ALLOW_DROP=true`. Export first.

## 0.1.1

- Ship `py.typed`, so type checkers use the package's annotations.
- Leave the labeling web app out of the wheel. It could not run from an
  installed wheel (its JS assets and migrations are not packaged); run it from a
  checkout or the `Dockerfile.web` container. The offline `croatian-stemmer-labels`
  command is unchanged.
- `croatian_stemmer.__version__` now comes from the installed package metadata.
- README: how the rules were tuned and the full repository layout.
- The sdist now carries `docs/labeling.md` and no longer carries `tests/web`,
  `docs/research.md` or `.gitignore`.

## 0.1.0

First release. A rule-based Croatian stemmer extending the Ljubešić–Pandžić
v0.1 rules with verb, participle, jotation and fleeting-*a* handling, tuned on
hr500k and checked on held-out ParlaMint-HR. Ships as a Python library with a
`croatian-stemmer` command, and as the `dict_croatian_stem` PostgreSQL text
search dictionary that produces identical stems. Includes offline tools for
preparing and scoring human labels (`croatian-stemmer-labels`).
