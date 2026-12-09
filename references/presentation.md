# Academic PowerPoint workbench

`scripts/deck.py` uses Python 3.9+ with `lxml` 4.9+ to inspect and edit the OPEN XML package. Use the platform's actual office renderer and PDF tools for rendering. For example, when LibreOffice and Poppler are preinstalled, `soffice -env:UserInstallation=file:///app/work/office-profile --headless --convert-to pdf --outdir /app/output /app/output/talk.pptx` exports PDF, and `pdftoppm -png -r 120 /app/output/talk.pdf /app/output/slide` renders the pages. Record the renderer version and verify the produced files. A template or starting deck stays part of the evidence record. Name slides and record the audience and source versions before making edits.

```sh
python3 /skills/weekly-skill/scripts/deck.py inspect /input/artifacts/template.pptx --out /app/work/inventory.json
python3 /skills/weekly-skill/scripts/deck.py build /app/work/plan.json --pptx /app/output/talk.pptx --audit /app/output/slide-evidence.json
```

## Plan fields

- `template`: the actual editable, macro-free PPTX or POTX path, absolute or relative to the plan. The `inspect` report lists one-based slide positions, shared layout part paths and placeholders and may help determine which presentation is the starter. Use the exact starter when editing. For each planned slide give `source_slide` to edit an existing slide by position, or give `layout` with an actual layout part path to add a new slide. The final output order is the order of the plan. Layouts, masters and themes are checked for byte preservation, and copied slots keep their template references. Move or remove slides only when the original request calls for it. Use the native office editor for templates with complex animated sequences, custom shows, embedded objects requiring edits, or slide systems beyond this helper.
- `audience`, `slide_count` and `duration_seconds`: the actual slide count and time budget. Each slide has a stable `id`, `claim`, positive `seconds`, `notes`, `evidence` and `text` operations. The total of the per-slide times cannot exceed the budget. Keep notes distinct from slide copy and include purpose or transition and uncertainty where applicable. The helper appends usable source locators to the notes, while preserving the passage supplied as speaker text.
- A text operation selects exactly one editable shape by `shape_id` or a placeholder by `placeholder` index (an integer from `inspect`). It supplies `paragraphs`, a list of strings or a single string, and optional `evidence`. Geometry and style references remain on the source shapes. A whole-shape text edit uses the initial text run style for the replacement text and reuses the available paragraph list styles. For mixed emphasis inside a specific original run, precise inline substitutions or complex template slots, use the native office editor and record the changed object identifiers.
- `figures` optionally attaches one or more actual source PNG images per slide. Each item has `id`, `source`, `box_in` as `[left, top, width, height]` in inches, `alt` and `evidence`. The helper preserves aspect ratio within the rectangle and the picture remains an individually selectable object. Place a concise visible figure reference in an existing citation slot if required. PNGs should come from the actual input visuals or a careful source crop preserving keys, units and meaningful axes. For required native tables or charts, recreate them as editable objects from the verified table, or retain editable originals and use the specialized native editor.
- Top-level `sources` maps each evidence ID to `source`, `locator`, `statement` and optional `version`. File checksums are added when paths resolve. Put the most precise locator possible, such as a printed page and Fig. 2b, the outcome units and the associated condition. A slide or figure must cite known keys. `audit` reports output slide numbers and parts, cited evidence, actual layout used, note sources and checksums. Renderer checks remain a separate step.

## Minimal synthetic example

This fabricated example assumes a local template named `template.pptx` with an editable first slide containing title placeholder 0 and body placeholder 1. It demonstrates the interface using a synthetic note `example-paper.txt`, whose first two lines state a paired instrument comparison and that the scale was the same for both readings.

```json
{
  "template":"template.pptx","audience":"Laboratory group","slide_count":1,"duration_seconds":70,
  "sources":{"p1":{"source":"example-paper.txt","locator":"lines 1–2","statement":"Both samples were compared using the same scale."}},
  "slides":[{"id":"comparison","source_slide":1,"claim":"A paired comparison used a shared scale","seconds":65,
  "notes":"Explain that the measurement scale was fixed for both samples before discussing the comparison.","evidence":["p1"],
  "text":[{"placeholder":0,"paragraphs":"A paired instrument comparison"},{"placeholder":1,"paragraphs":"Both samples used the same scale."}]}]
}
```

Example output is a one-slide, editable PowerPoint deck with the two filled placeholders, source-linked notes and a slide-evidence entry for `comparison`. Render the slide and check inherited template geometry, note location, font readability and full visibility. Use a fresh local output path when invoking Office or exporting another revision.
