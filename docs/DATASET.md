# How the dataset was built

## Sources

| Recording | Duration | Type | Speakers |
|---|---|---|---|
| ep1_cartes | 10.6 min | Banque de France podcast "L'Éco en court" (reuse authorised, see `data/original`) | host and guests |
| ep2_productivite | 9.9 min | same podcast, with radio clips | host, radio clips |
| bcbs239 | 15.5 min | simulated meeting written and recorded by the group | one speaker |
| blanchiment | 32.1 min | legal podcast on money laundering | two speakers |
| lcbft | 25.3 min | scripted AML/CFT webinar | one speaker |

Each recording comes with a reference transcript (PDF, no timestamps) and a business glossary (Word).

## Steps

1. **Extraction** (`meeting data extract`). The PDF text is kept as is; only page headers, section titles and
   hosting notices are removed (they are listed in `dropped` for checking). Speaker labels are detected.
2. **Timestamps** (`meeting data transcribe`, `meeting data align`). Whisper large-v3 transcribes the full
   recordings with word timestamps; the PDF text is aligned word by word on them, so every PDF paragraph gets a
   start and end time.
3. **PDF vs audio check.** The PDFs are not verbatim: jingles and outros are missing, interview passages are
   shortened, the speakers of the meeting and the webinar improvise around their script, and one PDF contains an
   outro that is not in the audio. A raw comparison would therefore overstate transcription errors.
4. **Excerpt selection** (`meeting data select`). Windows of 100 to 200 seconds cut on paragraph boundaries,
   scored by the number of glossary terms and penalised where the PDF and the audio disagree. Two excerpts per
   long recording, one per episode; the second meeting excerpt is forced on the action plan.
5. **Verbatim references** (`meeting data build`, `auto-resolve`, `finalize`). For each excerpt, every
   disagreement between the PDF and Whisper is marked in a review file (126 in total). A second model
   (Whisper large-v2) pre-sorts them: homophones keep the PDF spelling (the audio cannot decide); short word
   swaps always go to a person, since both Whisper models can make the same mistake; otherwise a disagreement is
   resolved only when the second model confirms exactly one version in context. 78 were pre-sorted (logged in
   `data/work/reviews/<id>.auto.json`), the remaining 48 were resolved by listening, and every file was then
   checked and marked as reviewed.
6. **Term annotation** (`meeting data annotate`). Glossary terms spoken in each validated text are counted;
   the longest match wins ("LCB-FT" is not also counted as "LCB" and "FT"). 120 occurrences in total.
7. **Meeting annotation** (`meeting_actions` in `annotations.json`, one entry per excerpt). Decisions, actions
   and open questions with the exact quote and its timestamps, for both BCBS 239 excerpts: bcbs239_1 (dev, an
   explanation of good practices: 4 actions said as "we must / we can", plus 5 general rules marked `optional`,
   neither expected nor counted as wrong) and bcbs239_2 (test, the action plan: 1 decision, 6 actions,
   1 open question). Nobody is named and no date is given: `who` and `when` are null, and the assistant must
   not invent them. Status: to be validated by the group.

## Known limits

- The reference texts started from the PDF and Whisper's output, then were corrected by listening. Where a
  passage was improvised, the validated text may follow Whisper's wording, which can slightly favour the
  unadapted Whisper in the comparisons.
- The simulated meeting has a single speaker and names no owner and no deadline, so "who" and "when" are empty
  in its annotations. It tests that the system does not invent them, but cannot test their extraction.
- Section titles of three parts are missing from the financial crime glossary (Word file), so 50 of its terms
  are filed under the same category.
