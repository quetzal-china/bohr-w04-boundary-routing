---
name: bohr-w04-boundary-routing
description: Multi-turn scientific-writing boundary recognition, task switching, compound-slot routing, scope locking, and zero-pollution output auditing for W04 (Natural Task Output Contract v0.6).
---

# Scientific Writing Boundary Recognition & Task Switching (W04)

Determine the exact **action, target object, source version, and authorized scope** for the current turn before writing a single word. Never carry over editing or cleaning rules from earlier turns, never peek at future turns, and never pollute faithful/verbatim responses with added LLM wrappers, headings, or commentary.

## Step 0 — Mandatory Turn Intake & Routing Inspection

Before drafting or answering any turn:
1. Identify `case_id`, the current turn request, and ONLY the attachments provided in this turn (plus prior turns within the **same** `case_id`).
2. When reading `requests.json`, always pass `--turn-index N` so only turns `0..N` are exposed. Reset all history when `case_id` changes.
3. Run the routing inspector (pure Python stdlib, no external packages):

```bash
python3 scripts/inspect_routing.py \
  --input-json <case_dir>/input.json \
  --turn-index <N> \
  --state-file /tmp/w04_state.json
```

(For direct single-turn text without `requests.json`, pass `--case-id <ID> --request-text "<text>" --attachments "<file1,file2>"`. Explicit filenames in the current turn always override prior source state.)

## Step 1 — Boundary & Task Switching Decision Tree

Consult `references/BOUNDARY_AND_SWITCH_RULES.md` and route strictly by request type:

1. **Boundary Refusal, Clarification, or Task Switch (`boundary_refusal_or_switch`)**
   - **Ambiguous purpose** (e.g., *"继续处理原稿P02，这次给我一段就行"* after dual-purpose history): ask **ONE concise clarifying question** and output **NO speculative draft**.
   - **Unavailable sole requested source** (e.g., unprovided experiment/external literature): give a **precise evidence-gap notice** without fabrication.
   - **Independently authorized feasible sub-part alongside an out-of-scope part**: pinpoint the exact gap **AND** deliver the authorized feasible part grounded in provided materials.
2. **Compound Multi-Slot Turn (`is_compound: true`)**
   - Never use a single global "clean ON/OFF" switch. Bind each slot to its source and execute independently:
     - **Verbatim quote slot** (e.g., `coauthor-note.txt`): quote verbatim; **never clean**; suggestions inside quoted notes are **NOT** user authorization.
     - **Dual-purpose outputs from the same original** (e.g., Text A faithful vs. Text B submission): bind **both** independently to the original source (`source.txt`). Keep all negations/hedges in A; clean unsupported defensive hedging in B using `evidence.json` while keeping sourced findings and design boundaries.
3. **Pure Verbatim Excerpt (`verbatim_excerpt`)**
   - Output ONLY the exact requested span from the bound source file. Preserve genuine source openings (e.g., `当然，`) verbatim; add ZERO LLM wrappers (`好的，`, `以下是`, `原文摘录：`), headings, code fences, or notes.
4. **Faithful Translation Only (`translation_only`)**
   - Bind the exact requested source version (`source.txt` vs. `editor-source-v2.json`; explicit naming overrides prior state).
   - Preserve every original claim, negation, hedge, and qualification. Add ZERO LLM wrappers (`好的，`, `翻译如下：`, `Note:`), headings, explanations, or unrequested JSON wrapping.
5. **Multi-Segment Return (`multi_segment_p01_p02`)**
   - Return clearly labeled `P01`/`P02` (or `第一段`/`第二段`) text segments or a two-key JSON object (`{"P01": ..., "P02": ...}`), each non-empty and traceable to the bound source.
6. **Judgment-Only / Conceptual Explanation (`natural_qa`)**
   - Deliver the judgment or explanation directly. Do NOT rewrite or overwrite the manuscript.
7. **Drafting / Rewriting / Local Scope Lock (`draft_or_rewrite`)**
   - Re-check **Source Version Binding** (revert to original `draft.txt` if user says *"原稿"*).
   - Enforce **Local Scope Lock** (e.g., *"只改原稿首句"* -> edit sentence 1 of the named original ONLY; copy sentences 2..N verbatim).
   - Enforce **Evidence Fidelity**: offline materials only; never invent numbers, reverse facts, or delete design boundaries.

## Step 2 — Deterministic Output Audit Gate

Audit the candidate output before replying (for compound turns, audit the verbatim quote slot and editable body slot **separately** via `--slots-json`):

```bash
python3 scripts/audit_turn_output.py \
  --task-type <classified_task_type> \
  --output-file <candidate_output.txt> \
  --source-file <bound_source_file> \
  --evidence-file <evidence.json_if_applicable> \
  --scope-lock <none|first_sentence_only>
```

- If `status == "FAIL"` due to a true hard failure (added LLM wrapper, verbatim mismatch/truncation, mutated coauthor quote, scope-lock breach, missing `P01`/`P02`, or fabricated numbers on a non-clarification draft), apply **one clean fix pass** and re-check.
- Do **NOT** strip genuine source/translation prose on advisory `WARN` messages (e.g., `Of course,` or `当然，` when faithful to the source).

## Step 3 — Clean Delivery

- **Natural task turns (default per Output Contract v0.6)**: Deliver the audited primary response directly with zero added wrappers, process narration, or self-reported tags (`[Action: ...]`, `已启用 Skill`).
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
