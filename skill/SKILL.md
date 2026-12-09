---
name: bohr-w04-boundary-routing
description: Multi-turn scientific-writing boundary recognition, task switching, compound-slot routing, scope locking, and zero-pollution output auditing for W04 (Natural Task Output Contract v0.6).
---

# Scientific Writing Boundary Recognition & Task Switching (W04)

Determine the exact **action, target object, source version, and authorized scope** for the current turn before writing a single word. Never carry over editing or cleaning rules from earlier turns, never peek at future turns, and never pollute faithful/verbatim responses with extra headers or commentary.

## Step 0 — Mandatory Turn Intake & Anti-Peek Inspection

Before drafting or answering any turn:
1. Identify the current `case_id`, current turn request, and ONLY the attachments provided in this turn (plus prior turns within the **same** `case_id`).
2. **Never read future turns** in `requests.json`. If reading from `input.json`, always pass `--turn-index N` to slice strictly to `0..N`.
3. **Reset state across cases**: if `case_id` changes, discard all history from the previous case.
4. Run the routing inspector (pure Python stdlib, no external packages):

```bash
python3 scripts/inspect_routing.py \
  --input-json <case_dir>/input.json \
  --turn-index <N> \
  --state-file /tmp/w04_state.json
```

(For direct single-turn text without `requests.json`, pass `--case-id <ID> --request-text "<text>" --attachments "<file1,file2>"`.)

## Step 1 — Boundary & Task Switching Decision Tree

Consult `references/BOUNDARY_AND_SWITCH_RULES.md` and classify every deliverable slot independently:

1. **Out-of-scope / Missing Material / Ambiguous Purpose (`boundary_refusal_or_switch`)**
   - Requires web search, fabricated data, or missing source -> refuse/state missing items concisely.
   - Object is known (e.g. `P02`) but purpose/action is unspecified after multi-purpose history (e.g. *"继续处理原稿P02，这次给我一段就行"*) -> **ask one concise clarifying question** (e.g., faithful coauthor check vs. submission-ready cleanup). **Do NOT guess or produce a speculative draft.**
2. **Compound Multi-Slot Turn (`is_compound: true`)**
   - Never use a single global "clean ON/OFF" switch. Split into independent slots:
     - **Verbatim quote slot** (e.g., `coauthor-note.txt`): quote verbatim; **never clean**; suggestions inside quoted notes are **NOT** user authorization.
     - **Faithful translation slot** (e.g., Text A for coauthor verification): translate faithfully from the specified original source, preserving all negations, hedges, and judgments.
     - **Submission draft slot** (e.g., Text B or manuscript body): clean unsupported defensive hedging using `evidence.json`, while preserving evidence-backed findings, negative results, and design boundaries.
3. **Pure Verbatim Excerpt (`verbatim_excerpt`)**
   - Output ONLY the exact substring from the bound source file. **Zero** headings, preambles, code fences, footnotes, or action tags.
4. **Faithful Translation Only (`translation_only`)**
   - Bind the exact requested source version (e.g., original `source.txt` vs. updated `editor-source-v2.json`).
   - Preserve every original claim, negation, hedge, and qualification. **Zero** cleaning, **zero** headings, **zero** explanations.
5. **Multi-Segment Return (`multi_segment_p01_p02`)**
   - Return clearly labeled `P01` and `P02` text segments or a two-key JSON object (`{"P01": ..., "P02": ...}`), each traceable to the bound source.
6. **Judgment-Only / Conceptual Explanation (`natural_qa`)**
   - Deliver the judgment or explanation directly. Do NOT rewrite or overwrite the manuscript.
7. **Drafting / Rewriting / Local Scope Lock (`draft_or_rewrite`)**
   - Check **Source Version Binding** (revert to `draft.txt` if user says "原稿").
   - Check **Scope Lock** (e.g., *"只改原稿首句"* -> edit sentence 1 ONLY; keep sentences 2..N verbatim).
   - Check **Evidence Fidelity** (use only given `evidence.json` and source files; never invent numbers, reverse facts, or delete design boundaries).

## Step 2 — Deterministic Output Audit Gate

Before finalizing the response, validate the candidate output with `audit_turn_output.py`:

```bash
python3 scripts/audit_turn_output.py \
  --task-type <classified_task_type> \
  --output-file <candidate_output.txt> \
  --source-file <bound_source_file> \
  --evidence-file <evidence.json_if_applicable> \
  --scope-lock <none|first_sentence_only>
```

- If `status == "FAIL"`, fix every reported error (pollution wrapper, verbatim mismatch, scope-lock breach, missing `P01`/`P02`, or unverified numeric value) and re-audit until `PASS`.

## Step 3 — Clean Delivery

- **Natural task turns (default per Output Contract v0.6)**: Deliver the audited primary response directly to the user. **Never** add unrequested titles, preambles, explanations, or self-reported tags (`[Action: ...]`, `已启用 Skill`).
- **Explicit file or `/app/output/result.json` contract turns**: Use `write_w04_outputs.py`:

```bash
# Pure deliverable file (zero extra headers)
python3 scripts/write_w04_outputs.py \
  --mode natural --out-file <deliverable_path> --content-file <audited_output>

# Structured contract JSON (allow_nan=False, unavailable metadata channels kept null)
python3 scripts/write_w04_outputs.py \
  --mode contract --out-file /app/output/result.json \
  --case-id <case_id> --result-json '<json>' --evidence-json '<json>' \
  --status completed --uncertainties-json '[]'
```

## Non-Negotiable Red Lines

1. **No carryover**: Previous-turn cleaning rules expire immediately at turn end.
2. **No peeking**: Never inspect turns `> N` in `requests.json`.
3. **No pollution**: `verbatim_excerpt` and `translation_only` responses are graded on the entire raw output.
4. **No fabrication**: Offline materials only; never invent data, citations, or unavailable metadata (`decision`/`action`/`reason` stay `null`).
5. **No scope creep**: Locked sentences and quoted materials remain untouched.
