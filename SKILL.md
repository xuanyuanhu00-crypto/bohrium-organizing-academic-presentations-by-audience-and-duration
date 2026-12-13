---
name: organize-academic-presentations-by-audience-and-duration
description: Organize an academic talk for a specified audience, time limit and slide count. Select slide narratives and evidence, prepare a timed speaker script and source-linked Q&A, then build and verify an editable PowerPoint presentation from supplied materials.
---

# A Skill for Organizing Evidence-Based Academic Presentations

Read the exact work order, `/input/case.json`, `task.md`, the actual research source and the supplied PPTX or starter. Identify the audience's background, what the audience must understand or decide, the language, whether the time includes Q&A, exact slide count, required evidence and template. Preserve the actual `case_id`, every `output_contract` field and type, and required filenames in `/app/output/result.json`. Work under `/app/work`.

## Shape the evidence to the audience and time

- Give the talk one audience-specific objective. For a lab audience, foreground what was measured, the control and the next diagnostic decision. For a defense audience, tie novelty to the comparator and state the line between demonstrated and speculative. For a review audience, surface the conclusion, evidence strength and important limitations early. Follow the actual work order when it requires a different sequence or mix.
- Read the actual source and separate direct evidence, arithmetic derivations, source interpretations and unknowns. Record file version, exact page, section, panel, table row or data column and verified values. Check figure scales, controls, denominators, units, uncertainty and meaningful digits. For potentially hazardous material, present high-level scientific context and evidence without operational instructions.
- Set one role per required slide. Write a concise script and a fuller alternative using the same source facts. Rank the alternatives for this audience and account for silent reading and transitions. For each limitation, condition or result the listener must hear, verify its source and pin an approved spoken sentence in the slot's `spoken_witnesses` under its `required_spoken_evidence` ID. Include the approved sentence in each applicable candidate's actual notes and list the source ID in `spoken_evidence`. The [agenda planner](references/agenda.md) filters by the full sentences before choosing the set that fits. If it reports a time conflict, shorten task-authorized surrounding material while retaining the approved sentences. Record measured rehearsal time when available and label the planning estimate as such.
- Prepare two or more likely questions when the work order allows, using the audience's next decision to choose them. Each answer cites a source point or file, identifies the relevant slide if the source is shown, and states the boundary beyond which an answer needs more evidence. Keep Q&A as notes or a separate deliverable unless the case explicitly grants slides for it.

## Build, export and check the actual presentation

- Start from the supplied template or the exact starting deck for an edit. Inspect layouts, editable slots, existing figures and style. The [PowerPoint workbench](references/presentation.md) describes `deck.py` for populating actual native slots, preserving template parts, inserting real PNG evidence and writing speaker notes. Use a native editor where existing chart, table or other editable structures require precise changes. Cite charts visibly where requested. Keep follow-up discussion separate from factual changes.
- Open the final PPTX and verify its layout, page count, editable objects and each page's actual speaker notes. The native builder reopens and checks the chosen script and approved sentences in the actual editable notes before publishing. Export a real PDF and rendered PNG previews using the available office renderer. Check centered placement, font compatibility, legibility, figure crop and exact values against the actual source. Keep the timeline, page-to-evidence map, questions and actual export checks. Save a usable partial early if a source, renderer or template requirement fails and record the exact unmet condition in the result.

In the agenda work order, set `spoken_pronunciations` for unfamiliar scientific labels that take substantially longer to say than their written form. For example, `{"2.10 mV":"two point one zero millivolts"}`. Set a variant's `transition_seconds` for deliberate pauses or slide transitions in addition to silent reading time. The planner includes both when choosing a script and preserves native note text. Use the actual language and speaking pace, and report rehearsal times only when measured.

## Render and finish

For a deck at `/app/output/presentation.pptx`, run the bundled renderer:

```bash
python scripts/delivery.py render /app/output/presentation.pptx /app/output
```

The command uses LibreOffice, pypdf and pdftoppm. Pass `--count` for the exact requested count. If a version of the deck has been exported by the provided native renderer, pass that same version's PDF via `--native-pdf` and its actual version via `--renderer-version`. The export record identifies supplied versus regenerated files. An optional `--witnesses` JSON such as `{"2":["2.10 mV"]}` verifies exact critical visible text on those PDF pages. Inspect every real preview for figure legibility, logical reading order, clipping and alignment.

Write the original root fields and types from the actual case into `result.json`. Check field presence and deliverable files with `python scripts/delivery.py check-result /input/case.json /app/output/result.json --artifact presentation.pptx --artifact presentation.pdf`. Add the requested artifact paths as needed. When a required export cannot be completed, keep the editable draft and record the actual partial status and reason.
