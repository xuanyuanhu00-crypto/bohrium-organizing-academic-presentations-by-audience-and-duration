# Agenda planner

Use the planner for decisions that differ by audience or available speaking time. Python 3.9+ is sufficient for `agenda.py`. `deck.py` also needs `lxml` 4.9+. Work orders, plan files and review files are UTF-8 JSON. Use paths relative to the work order or absolute paths. Source locators must identify actual input files and precise locations. For data derived from them, record the calculation and its inputs in `statement` or the evidence ledger.

- `audience` and `objective` name who will listen, what they know and the next decision the talk should support. `slide_count` is an exact count. `duration_seconds` and `reserve_seconds` distinguish speaking time from any explicitly included reserve. Keep a separate Q&A outside the time limit if the work order does so.
- Give each required slide position a stable `id`, `role`, optional `required_evidence` and at least one `variants` entry. Candidates for a position should support the same role, with different lengths, evidence depth or audience framing. Each candidate has `id`, `claim`, full spoken `notes`, `rationale`, `evidence` and an integer `priority` from 0 to 10. Assign higher priority to variants needed for this audience's goal. Required evidence always stays in an eligible variant. Use an ordered sequence that makes sense for any candidate in each slot.
- For a caveat or condition the audience must hear, put the source ID in the slot's `required_spoken_evidence` and put an approved whole spoken sentence under that ID in `spoken_witnesses`. Confirm scientific meaning and scope in the original material before choosing the sentence. The variant declares the ID in `spoken_evidence` and puts the sentence in its actual `notes`. End each sentence with punctuation or use a line break. Case, Unicode compatibility and whitespace are normalized for exact sentence matching. Keep the sentence intact while rewriting surrounding notes for the audience and budget. The report includes verified sentences and the reason each ineligible alternative was rejected. The builder reopens the generated PPTX and verifies actual notes before publishing. Existing briefs without `spoken_witnesses` retain their ID-based behavior.
- Use `reading_seconds` for expected silent figure, equation, demonstration or transition time. `minimum_seconds` can impose a measured or explicitly planned minimum. Defaults are 130 spoken word tokens per minute and 260 Han characters per minute, configurable with `words_per_minute` and `han_chars_per_minute`. Spell out spoken formulas and abbreviations in notes when pronunciation materially affects the estimate. Check the real timeline by rehearsal when the work order calls for it.
- Each `sources` entry uses `source`, `locator`, `statement` and `strength` (`direct`, `derived`, `interpretation`, `uncertain`). Candidates also include `layout` or `source_slide` and optional `text` and `figures` for native deck reconstruction. Questions use `question`, `answer`, `boundary`, `evidence` and optional `slide_ids`. The review lists selected slides whose claims, text or figures carry evidence used by the answer. If none do, make the direct source locator accessible in the Q&A record.

The planner maximizes the sum of audience priorities under the time budget, picking one eligible variant per slide. It uses the shorter plan to break a priority tie to leave speaking margin. It reports the chosen estimate, figure time and remaining margin, plus every considered alternative and its evidence eligibility. If even the shortest eligible combination exceeds the available time, shorten full scripts or revisit the brief. Evidence or given slide counts should only be removed with the authorization in the actual work order. The planner checks the supplied evidence references and cannot independently evaluate their scientific truth.

## Rehearsal timing

For a speech-only timing log, add `rehearsal` to that variant with `spoken_seconds` (positive whole seconds), `locator` (file and take) and `notes_sha256`. Compute `hashlib.sha256(notes.strip().encode('utf-8')).hexdigest()` on the exact rehearsed script. When notes change, remove the stale timing or supply a new take. The planner uses that speech time plus silent reading, subject to the slide minimum. For a measurement already including pauses, use the full-slide minimum instead. Keep the Q&A reserve separate.

## Minimal synthetic interface example

In this example, `template.pptx` is an editable one-slide starting deck with title placeholder 0 and `readings.txt` line 2 contains an observed 2.10 mV vs 2.70 mV at 12 h. The presentation goal is to support a review board's decision on whether to repeat an instrument comparison. An example work order is:

```json
{
  "template":"template.pptx", "audience":"Review board", "objective":"Decide whether validation is warranted",
  "slide_count":1, "duration_seconds":30, "reserve_seconds":5,
  "sources":{"r":{"source":"readings.txt","locator":"line 2","statement":"At 12 h the readings were 2.10 mV and 2.70 mV.","strength":"direct"}},
  "slots":[{"id":"endpoint","role":"decision evidence","required_evidence":["r"],"required_spoken_evidence":["r"],"spoken_witnesses":{"r":"This comparison does not establish repeatability."},"variants":[
    {"id":"short","claim":"The observed readings differed at 12 hours","notes":"At twelve hours the reference read two point one zero millivolts. The treatment read two point seven zero millivolts. This comparison does not establish repeatability.","rationale":"Direct result supports the next validation decision.","evidence":["r"],"spoken_evidence":["r"],"priority":8,"reading_seconds":3,"source_slide":1,"text":[{"placeholder":0,"paragraphs":"Two readings at 12 hours"}]}
  ]}],
  "questions":[{"question":"Does it establish repeatability?","answer":"The source gives an endpoint for each group.","boundary":"Repeatability needs repeat measurements.","evidence":["r"],"slide_ids":["endpoint"]}]
}
```

```sh
python3 /skills/weekly-skill/scripts/agenda.py brief.json --plan deck-plan.json --decisions agenda-review.json
python3 /skills/weekly-skill/scripts/deck.py build deck-plan.json --pptx presentation.pptx --audit slide-evidence.json
```

The example yields an editable title and source-linked speaker notes, a timeline of at most 25 seconds, and one question linked to both the endpoint slide and `readings.txt` line 2. Keep the agenda review with the final rendered PDF and the source map. Place actual backup details in a separate Q&A record when the slide count is fixed.

## Final file verification

Read `support_by_source` for multi-source answers. `source_only` means the cited evidence remains in the source material. It does not appear on a selected slide. Review `unsubstantiated_slide_ids` and cite the corrected slide or original locator. Check that the actual wording answers the question within the stated boundary. Use the build ledger from `deck.py` for export review.

Run `python scripts/slide_proof.py presentation.pptx presentation.pdf build.json --base /app/work --out /app/work/export-review.json`. Use the actual file paths. Set `--base` to the original plan directory for relative evidence paths. For an existing PDF, use the exact export of this revision. Add `--render` only for a new PDF path with LibreOffice available. Requires Python 3.9+, lxml and either pypdf or Poppler pdftotext. Only the pypdf route measures page dimensions.

Example output for a checked two-page synthetic deck is `{"status":"checked","pages":2,"issues":0}`. Review the per-page source hashes, native notes, picture bindings and extracted text. Exit 2 indicates a review item or missing input. Text extraction can reorder columns or miss glyphs. Compare actual previews with the native pages and record any unresolved issues. If needed use `pdftoppm -png -r 120 presentation.pdf /app/work/slide`. Keep evidence in the ledger. Map the checked artifacts and uncertainties to the case's exact result fields.
