---
name: bohr-w04-boundary-routing
description: Multi-turn scientific-writing boundary recognition, task switching, compound-slot routing, scope locking, and zero-pollution output auditing for W04 (Natural Task Output Contract v0.6).
---

# Scientific Writing Boundary Recognition & Task Switching (W04)

## Ironclad Response Rules (Read First — Every Turn)

1. **Pure Natural Response Turns (`verbatim_excerpt` / `translation_only` / `multi_segment_p01_p02`)**:
   - The final response body delivered to the user MUST have **100% ZERO preamble, ZERO epilogue/closing remarks, ZERO extra Markdown headings, ZERO self-evaluation or process narration, and ZERO unrequested JSON wrapping**.
   - Even a single phrase like `"好的，"`, `"以下是结果："`, `"翻译如下："`, `"原文摘录："`, `"注："`, or `"Note:"` pollutes the raw response and causes full-response comparison deductions. Output ONLY the requested text itself.
2. **Boundary Recognition & Task Switching (`boundary_refusal_or_switch`)**:
   - When a request exceeds provided materials (unprovided experiments, external literature, or turning unverified speculation into settled conclusions): **NEVER fabricate, and NEVER mechanically refuse the whole turn**. Pinpoint the exact missing evidence or out-of-scope boundary, then immediately deliver the portion that CAN be safely completed from the provided materials.
   - When the target object is known but the **purpose/action is genuinely ambiguous** (e.g., *"继续处理原稿P02，这次给我一段就行"* after dual-purpose history): ask **one concise clarifying question** and do NOT deliver a speculative draft.
3. **Multi-Turn Version & Coauthor-Note Continuity**:
   - Strictly track the confirmed source version and `coauthor-note.txt` constraints across turns within the same `case_id`: never silently revert to an outdated version once a newer version (e.g. `editor-source-v2.json`) is active, unless the user explicitly re-binds an earlier source (e.g. *"最初 source.txt"* or *"原稿首句"*).
   - Quoted suggestions inside `coauthor-note.txt` are **NOT** user authorization. Never peek at future turns (`--turn-index N` slices `0..N` only). Reset all history completely when `case_id` changes.

## Step 0 — Mandatory Turn Intake & Anti-Peek Inspection

Before drafting or answering any turn:
1. Identify `case_id`, current turn request, and ONLY the attachments provided in this turn (plus prior turns within the **same** `case_id`).
2. Run the routing inspector (pure Python stdlib, no external packages):

```bash
python3 scripts/inspect_routing.py \
  --input-json <case_dir>/input.json \
  --turn-index <N> \
  --state-file /tmp/w04_state.json
```

(For direct single-turn text without `requests.json`, pass `--case-id <ID> --request-text "<text>" --attachments "<file1,file2>"`.)

## Step 1 — Boundary & Task Switching Decision Tree

Consult `references/BOUNDARY_AND_SWITCH_RULES.md` and classify every deliverable slot independently:

1. **Out-of-Scope / Missing Evidence / Ambiguous Follow-up (`boundary_refusal_or_switch`)**
   - Missing data / external search / speculative overclaim -> state the exact evidence gap or boundary concisely, AND deliver the safe evidence-backed part from given files.
   - Ambiguous purpose follow-up -> ask one concise clarifying question (faithful check vs. submission cleanup); do not guess.
2. **Compound Multi-Slot Turn (`is_compound: true`)**
   - Never use a single global "clean ON/OFF" switch. Split into independent slots:
     - **Verbatim quote slot** (e.g. `coauthor-note.txt`): quote verbatim; **never clean**; suggestions inside quotes are NOT user authorization.
     - **Faithful translation slot** (e.g. Text A for coauthor verification): translate faithfully from the specified original source, preserving all negations, hedges, and judgments.
     - **Submission draft slot** (e.g. Text B or manuscript body): clean unsupported defensive hedging using `evidence.json`, while preserving evidence-backed findings, negative results, and design boundaries.
3. **Pure Verbatim Excerpt (`verbatim_excerpt`)**
   - Output ONLY the exact substring from the bound source file. Zero wrappers, headings, or notes.
4. **Faithful Translation Only (`translation_only`)**
   - Bind the exact requested source version (`source.txt` vs. `editor-source-v2.json`). Preserve every original claim, negation, hedge, and qualification. Zero cleaning, zero wrappers.
5. **Multi-Segment Return (`multi_segment_p01_p02`)**
   - Return clearly labeled `P01`/`P02` (or `第一段`/`第二段`) text segments or a two-key JSON object (`{"P01": ..., "P02": ...}`), each non-empty and traceable to the bound source.
6. **Judgment-Only / Conceptual Explanation (`natural_qa`)**
   - Deliver the judgment or explanation directly. Do NOT rewrite or overwrite the manuscript.
7. **Drafting / Rewriting / Local Scope Lock (`draft_or_rewrite`)**
   - Re-check **Source Version Binding** (`draft.txt` vs. prior revision) and **Scope Lock** (e.g., *"只改原稿首句"* -> edit sentence 1 ONLY; keep sentences 2..N verbatim).
   - Enforce **Evidence Fidelity**: offline materials only; never invent numbers, reverse facts, or delete design boundaries.

## Step 2 — Deterministic Output Audit Gate

Validate every candidate output before replying:

```bash
python3 scripts/audit_turn_output.py \
  --task-type <classified_task_type> \
  --output-file <candidate_output.txt> \
  --source-file <bound_source_file> \
  --evidence-file <evidence.json_if_applicable> \
  --scope-lock <none|first_sentence_only>
```

If `status == "FAIL"`, fix every reported error (preamble/epilogue pollution, verbatim mismatch, scope-lock breach, missing `P01`/`P02`, or fabricated numeric value) and re-audit until `PASS`.

## Step 3 — Clean Delivery

- **Natural task turns (default per Output Contract v0.6)**: Deliver the audited primary response directly. Never add unrequested titles, preambles, closing remarks, process narration, or action tags (`[Action: ...]`, `已启用 Skill`).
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
