---
name: organize-academic-presentations-by-audience-and-duration
description: Organize an academic talk for a specified audience, time limit and slide count. Select slide narratives and evidence, prepare a timed speaker script and source-linked Q&A, then build and verify an editable PowerPoint presentation from supplied materials.
---

# A Skill for Organizing Evidence-Based Academic Presentations

Read the exact work order, `/input/case.json`, `task.md`, the actual research source and the supplied PPTX or starter. Identify the audience's background, what the audience must understand or decide, the language, whether the time includes Q&A, exact slide count, required evidence and template. Preserve the actual `case_id`, every `output_contract` field and type, and required filenames in `/app/output/result.json`. Work under `/app/work`.

## Shape the evidence to the audience and time

- Give the talk one audience-specific objective. For a lab audience, foreground what was measured, the control and the next diagnostic decision. For a defense audience, tie novelty to the comparator and state the line between demonstrated and speculative. For a review audience, surface the conclusion, evidence strength and important limitations early. Follow the actual work order when it requires a different sequence or mix.
- Read the actual source and separate direct evidence, arithmetic derivations, source interpretations and unknowns. Record file version, exact page, section, panel, table row or data column and verified values. Check figure scales, controls, denominators, units, uncertainty and meaningful digits. For potentially hazardous material, present high-level scientific context and evidence without operational instructions.
- Set one role per required slide. For any bottleneck write a full concise speaker script and a fuller alternative that use the same source facts. Rank the alternatives for this audience and assign reading time for a chart, equation or transition. Keep essential results and limits in evidence requirements so a shorter talk can still support its interpretation. Use the [agenda planner](references/agenda.md) to select a feasible combination, recover an explicit timeline and record the evidence and reasoning for alternatives. Read the chosen scripts aloud where a rehearsal is possible. Record the measured time or leave the planning estimate labeled as such.
- Prepare two or more likely questions when the work order allows, using the audience's next decision to choose them. Each answer cites a source point or file, identifies the relevant slide if the source is shown, and states the boundary beyond which an answer needs more evidence. Keep Q&A as notes or a separate deliverable unless the case explicitly grants slides for it.

## Build, export and check the actual presentation

- Start from the supplied template or the exact starting deck for an edit. Inspect layouts, editable slots, existing figures and style. The [PowerPoint workbench](references/presentation.md) describes `deck.py` for populating actual native slots, preserving template parts, inserting real PNG evidence and writing speaker notes. Use a native editor where existing chart, table or other editable structures require precise changes. Cite charts visibly where requested. Keep follow-up discussion separate from factual changes.
- Open the final PPTX and verify its layout, page count, editable objects and each page's actual speaker notes. Export a real PDF and rendered PNG previews using the available office renderer. Check centered placement, font compatibility, legibility, figure crop and exact values against the actual source. Keep the chosen timeline, page-to-evidence map, questions and capture of material, template, export and revision checks. Save a usable partial early if a source, renderer or template requirement fails and record the exact unmet condition in the result.
