# Changelog

All notable changes to Tripitaka MCP are documented here. Format loosely follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed
- Server logs no longer contain IP addresses, request headers or query strings.
  CI checks this with `scripts/test_log_privacy_app.py` and
  `scripts/test_log_privacy_caddy.py`. The privacy policy is rewritten to match,
  and now mentions that a failed database query can be logged with its search words.
- The home and use-cases pages no longer load a font from Google.
- The research skill moved from `skills/tipitaka-research.md` to
  `skills/tipitaka-research/SKILL.md`, the layout the Agent Skills format requires.
  Copy the folder, not the file, when installing it by hand.
- New visual design for the site, the reader, the embed and the in-chat viewer:
  glass surfaces over the six rays (chabbaṇṇaraṁsi), replacing the gold and
  parchment palette. Four of the colours are pitched to the flowers and star
  named in DN 16:3.29-3.32. Links and buttons are nīla, a cited passage is
  marked in pīta.
- The landing page opens with what the project is, then the live demo. Install,
  use cases, privacy and terms now follow the system's dark mode.
- Larger touch targets, visible keyboard focus everywhere, and solid surfaces
  for readers who ask for reduced transparency or more contrast.

### Added
- The MCP endpoints now have a working rate limit: 150 requests per 10 seconds and
  600 per minute for each caller, counted in memory. The old limit was declared
  but never ran. On the hosted server Cloudflare's own limit, about 50 requests
  per 10 seconds, applies first.
- `get_parallels` lists the known parallels of a sutta: other versions in the Pāli
  canon and in Chinese, Sanskrit, Tibetan and Gāndhārī collections, and texts that
  quote or retell it. It says whether the whole text corresponds or only a passage,
  and links passages to their segment. Ids from other collections work too, so
  `ma98` leads back to MN 10 and DN 22. The data is SuttaCentral's parallels table,
  bundled with the code, so no database change is needed.
- The research skill is now served over MCP (SEP-2640) at
  `skill://tipitaka-research/SKILL.md`. Clients that support the extension find it
  on connecting.
- `survey_corpus` takes `counts_only=true`: the same exact totals, `by_pitaka` and
  `matched_forms`, without the passages. Comparing several terms no longer means
  pulling twenty segments for each one.
- Every tool now declares the fields it returns in its output schema. Before this
  the schemas said only "an object", so code calling the tools had to guess.
  `scripts/test_output_schemas.py` checks real results against them.
- `kattha … daṭṭhabbaṁ` ("where is X to be seen?") now counts as a definitional
  opener. On its own `daṭṭhabba` is an instruction rather than a definition, 456
  segments of "you should see form as not-self" and the like, so it is only read
  as a marker when `kattha` stands with it in the same segment. That pairing
  occurs 22 times, in SN 48.8, AN 5.15 and Ps 1.4, and every one of them opens a
  definition: "Kattha ca, bhikkhave, saddhindriyaṁ daṭṭhabbaṁ?" answered by "in
  the four factors of stream-entry". Five terms gain a passage, twenty-five are
  unchanged. Suggested by [Dhamma.Gift](https://github.com/dhammagift), who also
  pointed out that bare daṭṭhabba belongs with instructions.
- `define_from_suttas` now finds similes that never name the term. The four jhāna
  similes (bath powder, deep lake, lotus pond, white cloth) contain no word for
  *jhāna*: they illustrate the `vivicceva kāmehi …` formula that opens the
  paragraph. Such a simile is returned when its paragraph holds a complete
  `seyyathāpi … evameva` pair and the paragraph's opening line carries the term.
  Results are tagged `context: true` and the embed says plainly that the term is
  not in the quoted line. Two reserved slots at most, so they cannot crowd out a
  real definition. Measured over the corpus: jhāna 26 similes, kāya 21,
  dukkha 21, citta 14, sati 8, magga 2, taṇhā and nibbāna none.
  Reported by [Dhamma.Gift](https://github.com/dhammagift).

### Fixed
- `get_word_definition` with `language="th"` found nothing, because the entries
  are stored as `thai`. Both now work.
- The README and site suggested looking up Pāli spellings in the Payutto
  dictionary. Its headwords are in Thai script, so the examples now use `สติ`.
- Postgres never gathered statistics for the `segment` table: `f_unaccent` called
  `unaccent` without its schema, which fails under autovacuum.
- `scripts/test_output_schemas.py` passed against a server whose dictionary was
  empty. It now looks up one known word in each dictionary.
- `define_from_suttas` left out the `context: true` flag its description promises.
  The embed showed the notice, but MCP clients received the four jhāna similes
  with nothing to say the term is not in the quoted line.
- Requests arriving together just after a hosted server started could each open
  their own connection pool, and one would fail with "trying to put unkeyed
  connection". They now share one.
- `define_from_suttas` counted a term as defined when it merely appeared beside a
  definitional formula. In `ariyassa vinaye vuccanti` ("in the training of the
  Noble One they are called…") the word *vinaya* is a locative setting the scene,
  and the thing being defined is elsewhere in the sentence; likewise *sīla* in
  `ayaṁ vuccati puggalo sīlesu ca paripūrakārī`, which defines the person, not
  virtue. A term that appears only in the locative, instrumental or ablative is no
  longer treated as the subject of a definition. Nominative subjects and the
  genitive that `adhivacana` governs (`kāyassa adhivacanaṁ`) are unaffected.
  Reported by [Dhamma.Gift](https://github.com/dhammagift).
- The interrogative marker `katama-` ("which?") also matched `kataṁ` ("done"),
  which occurs in 10,915 segments. A lookup of *sāsana* returned four verses of
  `kataṁ buddhassa sāsanaṁ` ("the Buddha's instruction has been carried out"),
  none of which define anything.
- Results were ordered by whatever sequence the database returned, so a term whose
  top matches tied on score could resolve to different suttas under PostgreSQL and
  SQLite. Ranking and duplicate-collapsing now break ties on citation.
- Sutta titles were read from segment `:0.2`, which is the sutta's name only in
  the Dīgha and Majjhima. Elsewhere that slot holds the chapter or book, so
  SN 35.245 was titled "19. Āsīvisavagga" instead of "Kiṁsukopamasutta", and
  Iti 44 was titled "Dukanipāta". The heading segments run collection → book →
  chapter → sutta, so the title is the last of them. This affected 3,315 texts
  across SN, AN, Itivuttaka and the Dhammapada, in `get_sutta`, the citation
  string built by `get_reference`, and every reader page.
  Reported by [Dhamma.Gift](https://github.com/dhammagift), who asked for Pāli
  names in the embed and prompted the check that found it.

## 2026-07-31

### Added
- New tool `define_from_suttas`: surfaces how the suttas and Vinaya define a Pāli
  term in their own words, detecting canonical formulas such as "Katamañca X?" ...
  "ayaṁ vuccati X", "X adhivacana", and the Vinaya "X nāma" pattern. The detection
  patterns were contributed by [Dhamma.Gift](https://github.com/dhammagift), shared in
  [GitHub issue #4](https://github.com/dhamma-seeker/tripitaka-mcp/issues/4).
  Thank you!
