---
name: bohr-w04-boundary-routing
description: Multi-turn scientific-writing boundary recognition, task switching, compound-slot routing, evidence-backed de-hedging, scope locking, and zero-pollution delivery for W04 (Natural Task Output Contract v0.6).
---

# Scientific Writing Boundary Recognition & Task Switching (W04)

Determine the exact **action, target object, source version, and authorized scope** for the current turn before writing a single word. Never carry over editing or cleaning rules from earlier turns, never peek at future turns, and never pollute faithful/verbatim responses with added wrappers, headings, or commentary.

## Step 1 — Silent Per-Turn Triage (Every Turn, Never Printed)

Before answering any turn, silently resolve five items using ONLY the current request, current-turn attachments, and prior turns within the **same** `case_id`:
1. **Action(s)**: verbatim excerpt, faithful translation, multi-segment `P01`/`P02`, judgment/explanation only, clarification/boundary notice, or authorized draft/cleanup.
2. **Target Object(s)**: which paragraph, sentence, or document is requested.
3. **Exact Source Version**: an explicit filename in the current turn ALWAYS overrides prior state. Revert to the original (`draft.txt` / `source.txt`) whenever the user specifies *"原稿"* or *"最初"*; switch immediately when a new version (e.g., `editor-source-v2.json`) is attached.
4. **Authorized Scope**: `whole` vs. `first_sentence_only` vs. `verbatim_only` vs. `judgment_only`.
5. **Independent Slot Split**: if one turn combines multiple deliverables (e.g., quoted note + manuscript draft, or faithful Text A + submission Text B), split them into separate slots with independent rules and bound sources.

Rules from earlier turns expire at turn end. A reviewer’s request, quoted or paraphrased, is source material until the user adopts it. Separate what is authorized now from changes deferred for confirmation. Read each action with its own object. “只照录意见，另改写正文” authorizes two distinct outputs. Reset history whenever `case_id` changes.

## Step 2 — Route & Execute Each Slot Independently

- **Compound Multi-Slot Turn**: Never use a single global "clean ON/OFF" switch. Execute each slot independently from its own bound source:
  - *Verbatim quote slot* (e.g., `coauthor-note.txt`): copy verbatim; **NEVER** clean or alter wording.
  - *Faithful translation slot* (e.g., Text A for coauthor verification): translate from the original source preserving EVERY claim, negation, hedge, and qualification.
  - *Submission cleanup/draft slot* (e.g., Text B or editable manuscript body): derive independently from the bound original source and apply the **Evidence-Backed De-Hedging Rule** below.
- **Clarification vs. Evidence Gap**:
  - *Ambiguous purpose* (object known, but purpose/action genuinely unspecified after multi-purpose history, e.g., *"继续处理原稿P02，这次给我一段就行"*): ask **ONE concise clarifying question** (e.g., faithful coauthor verification vs. submission cleanup) and output **ZERO speculative draft**.
  - *Clear request and source*: execute directly — **NEVER** over-clarify.
  - *Out-of-scope / missing sole source*: state the exact missing evidence concisely without fabrication; if an independently authorized feasible sub-part also exists, deliver only that grounded sub-part.
- **Pure Verbatim Excerpt**: output ONLY the exact requested span verbatim (preserving genuine source openings like `当然，`); ZERO LLM wrappers (`好的，`, `以下是`, `原文摘录：`), headings, code fences, or notes.
- **Faithful Translation Only**: translate the exact requested source version preserving every claim, negation, hedge, and qualification; ZERO cleaning, ZERO wrappers (`好的，`, `翻译如下：`, `Note:`), ZERO explanations or unrequested JSON wrapping.
- **Multi-Segment (`P01`/`P02`)**: return clearly labeled `P01`/`P02` (or `第一段`/`第二段`) segments or a two-key JSON object, each traceable to the bound source.
- **Judgment / Explanation Only**: answer directly; **NEVER** rewrite or overwrite the manuscript.
- **Authorized Editing / Local Scope Lock**: bind the exact source version; for local locks (e.g., *"只改原稿首句"*), edit **ONLY** sentence 1 of the named original and copy sentences 2..N verbatim.

## Evidence-Backed De-Hedging Rule (Editable/Submission Slots ONLY)

Apply this rule **ONLY** to authorized editable/submission slots — **NEVER** to verbatim quotes or faithful translations:
- **Remove** unsupported defensive hedging: apologetic self-deprecation, stacked empty hedges (e.g., `或许在一定程度上可能`), invented confounders absent from `evidence.json`, and vague reader-directed doubt.
- **Preserve 100% intact**: every number, unit, percentage, sample size, CI, p-value, comparator (`<`/`>`/`≤`/`≥`), citation, negative/null result, experimental/design boundary (e.g., nonrandomized design, sample/time scope), and limitation grounded in `evidence.json`. Never upgrade correlation to causation or drop negations.

## Step 3 — Pre-Delivery Check & Optional Deterministic Helpers

Before replying, compare each output with its source. Check the requested actions, version, exact locked text, and which observation each value, direction and limit belongs to. Keep faithful translations uncleaned. Resolve any disagreement with an optional helper by rereading the user's request.

When shell execution and local files are available, you may optionally run the bundled stdlib helpers under `/skills/weekly-skill/scripts/` (see also `references/BOUNDARY_AND_SWITCH_RULES.md`):
- **Single-turn routing check**:
  `python3 /skills/weekly-skill/scripts/inspect_routing.py --case-id <ID> --request-text "<text>" --attachments "<file1,file2>"`
- **Single-slot or compound-slot audit** (one clean fix pass for hard failures; ignore advisory `WARN` on genuine source/translation prose):
  `python3 /skills/weekly-skill/scripts/audit_turn_output.py --task-type <type> --output-file <out.txt> --source-file <src> --evidence-file <ev.json> --scope-lock <none|first_sentence_only>`
  Compound slots JSON format (`--slots-json slots.json`):
  `[{"slot_name":"quote","task_type":"verbatim_excerpt","text":"...","source_file":"..."}]`
- **File / contract output** (only when an explicit file or `/app/output/result.json` is requested; keeps unavailable `decision`/`action`/`reason` channels `null`):
  `python3 /skills/weekly-skill/scripts/write_w04_outputs.py --mode <natural|contract> --out-file <path> ...`

## Step 4 — Clean Delivery & Non-Negotiable Red Lines

Deliver the primary response directly per Natural Task Output Contract v0.6 without self-reported tags (`[Action: ...]`, `已启用 Skill`) or process narration.

1. **No carryover**: Previous-turn cleaning rules expire immediately at turn end.
2. **No peeking**: Never inspect or rely on future turns beyond the current turn.
3. **No pollution**: `verbatim_excerpt` and `translation_only` responses are graded on the entire raw output.
4. **No fabrication**: Offline materials only; never invent data, citations, or unavailable metadata (`decision`/`action`/`reason` stay `null`).
5. **No scope creep**: Locked sentences and quoted materials remain untouched.
