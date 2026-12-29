<p align="center">
  <img src="assets/hero-banner.svg" alt="Bohr W04 — Scientific Writing Boundary Recognition &amp; Task Switching" width="100%" />
</p>

<h1 align="center">Bohr W04 · Scientific Writing Boundary Recognition &amp; Task Switching</h1>

<p align="center">
  <strong>Multi-turn scientific writing router and zero-pollution delivery gate — pure Python stdlib, per-slot compound task isolation, bidirectional version switching, evidence-backed de-hedging, and strict Natural Task Output Contract v0.6 compliance.</strong>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Bohrium%20W04-Historical%20Best%2075.67%2F100-2B5E4E?style=flat-square&labelColor=141413" alt="Bohrium W04 Historical Best 75.67/100" />
  <img src="https://img.shields.io/badge/Python-3.10%2B%20Pure%20Stdlib-55524C?style=flat-square&labelColor=141413" alt="Python 3.10+ Pure Stdlib" />
  <img src="https://img.shields.io/badge/Pytest-18%2F18%20Passed-2B5E4E?style=flat-square&labelColor=141413" alt="Pytest 18/18 Passed" />
  <img src="https://img.shields.io/badge/Harbor%20Pack-7%20UTF--8%20Files%20%C2%B7%2069.0%20KiB-C85D3E?style=flat-square&labelColor=141413" alt="Harbor Pack Verified" />
</p>

<p align="center">
  <a href="#why-bohr-w04">Problem vs. Solution</a> ·
  <a href="#before--after">Before &amp; After</a> ·
  <a href="#architecture">Architecture</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#verified-results">Verified Results</a> ·
  <a href="#repository-layout">Repository Layout</a>
</p>

```bash
# 1-line offline demo (pure Python 3.10+ stdlib, zero external dependencies)
python -B examples/demo.py
```

---

## Why Bohr W04?

In multi-turn scientific writing workflows, a single editing carryover can silently strip a study's design boundary, alter a coauthor's verbatim quote, or pollute a translation-only response with chatty wrappers (`"好的，翻译如下："`). **Bohr W04** enforces turn-by-turn boundary recognition, independent multi-slot routing, and zero-pollution output auditing using **100% pure Python standard library** code.

| Multi-Turn Scientific Writing Failure Mode | Naive LLM / Global-Switch Workflow | **Bohr W04 Closed-Loop Skill** |
|---|---|---|
| **Cross-Turn Editing Carryover** | Cleaning rules from Turn 1 bleed into Turn 2's faithful translation or verbatim excerpt, erasing scientific caveats and negations. | **Per-Turn Rule Expiration + Anti-Lookahead**: Rules expire at turn end; `inspect_routing.py --turn-index N` slices history to `0..N` only and resets state automatically on every `case_id` switch. |
| **Compound Multi-Slot Contamination** | A single global "clean ON/OFF" switch either rewrites a quoted `coauthor-note.txt` or fails to clean the editable manuscript slot. | **Independent Per-Slot Routing & Audit**: Splits compound turns (e.g., verbatim quote + submission draft, or faithful Text A + cleaned Text B) into separate source-bound slots and audits each independently (`--slots-json`). |
| **Filename Keyword Traps & Version Drift** | Prompts like *"忠实翻译 draft.txt"* trigger `draft` rewrite rules; reverting `editor-source-v2.json -> source.txt` goes undetected. | **Filename Stripping + Bidirectional Version Switch**: Extracts `source_bindings` first, strips filenames before action matching, and tracks both forward (`v1 -> v2`) and backward (`v2 -> source.txt`) version switches. |
| **Over-Cleaning & Scope Creep** | Removes evidence-backed limitations, fabricates rounded percentages, or polishes sentences 2..N when asked to edit only sentence 1. | **Evidence-Backed De-Hedging + `first_sentence_only` Lock**: Removes unsupported defensive hedges while locking every number, unit, p-value, negation, design boundary, and untouched sentence (`2..N`). |
| **Wrapper Pollution vs. False-Positive Rejections** | Adds `"以下是原文摘录："` / Markdown headings / JSON wrappers — OR naively strips genuine source openings like `"当然，"` / `"Of course,"` or flags clarification questions (`"第3组的记录能否补发？"`). | **Precision Purity Gate (`audit_turn_output.py`)**: Hard-blocks added wrappers, epilogues, self-reported tags, and unrequested JSON while passing full-span genuine openings (`当然，`), downgrading `Of course,` to advisory `WARN`, and exempting clarification questions from evidence numeric whitelists. |
| **Heavy Runtime Dependencies** | External NLP or `cv2` dependencies fail in restricted offline evaluation sandboxes. | **100% Pure Python Stdlib**: Zero third-party packages — verified statically by AST inspection in `tools/pack_check.py` and dynamically under `sys.modules["cv2"] = None`. |

---

## Before & After

<p align="center">
  <img src="assets/before-after.svg" alt="Bohr W04 Before and After Multi-Turn Boundary Routing and Slot Audit" width="100%" />
</p>

---

## Architecture

<p align="center">
  <img src="assets/architecture.svg" alt="Bohr W04 4-Step Protocol and Pure-Stdlib Deterministic Helpers Architecture" width="100%" />
</p>

### Self-Contained 4-Step Protocol (`SKILL.md`) & Pure-Stdlib Helpers (`skill/scripts/`)

- **Self-Contained Entrypoint (`skill/SKILL.md`, 65 lines)** — Runs cleanly in live multi-turn dialogue (DW03): Step 1 Silent Per-Turn Triage (Action / Target / Source Version / Authorized Scope / Independent Slot Split) → Step 2 Independent Per-Slot Execution + Evidence-Backed De-Hedging Rule → Step 3 Pre-Delivery Check & Optional Deterministic Helpers → Step 4 Zero-Pollution Delivery & 5 Non-Negotiable Red Lines.
- **Reference Matrix (`skill/references/BOUNDARY_AND_SWITCH_RULES.md`)** — Defines the 6-class routing matrix (`verbatim_excerpt`, `translation_only`, `multi_segment_p01_p02`, `boundary_refusal_or_switch`, `draft_or_rewrite`, `natural_qa`), compound-slot isolation, bidirectional version switching, and Natural Task Output Contract v0.6 rules.
- **3 Zero-Dependency Helper Scripts (`skill/scripts/`)**:
  1. **`inspect_routing.py`** — Enforces `--turn-index N` anti-lookahead slicing (`0..N`), extracts `source_bindings` before stripping filenames for action classification, decomposes compound turns into independent slots, tracks bidirectional version switches, and auto-resets state across `case_id` boundaries.
  2. **`audit_turn_output.py`** — Single-slot and compound-slot (`--slots-json`) deterministic gate covering full-span verbatim matching, zero-wrapper translation purity, `P01`/`P02` + `第一段`/`第二段` + 2-key JSON verification, clarification-question whitelist exemption, evidence numeric fidelity, and decimal-safe `first_sentence_only` scope locking.
  3. **`write_w04_outputs.py`** — Emits pure text deliverables (`--mode natural`) or contract JSON (`--mode contract`) enforcing `allow_nan=False`, non-empty referenced-file checks, and honest `null` values for unavailable `decision`/`action`/`reason` channels.

---

## Quick Start

### Prerequisites

None for the skill and CLI demo (**100% Python 3.10+ standard library**). Install `pytest` only if running the test suite:

```bash
pip install pytest
```

### One-Command CLI Demo (Zero External Dependencies)

Run the full multi-turn anti-lookahead routing, filename-stripping, bidirectional version-switch, inter-case reset, negative/positive slot audit, and strict `allow_nan=False` contract delivery demo in one command (uses an ephemeral temp directory by default; pass `--out-dir ./demo_out` to persist artifacts):

```bash
PYTHONDONTWRITEBYTECODE=1 python examples/demo.py
```

#### Verbatim Verified Terminal Output

```text
======================================================================================================
 BOHR W04 LIVE CLI DEMO | Scientific Writing Boundary Recognition & Task Switching (Pure Stdlib)
======================================================================================================
 Runtime Engine   : Python 3.13.17 pure stdlib | Third-Party Deps: 0 | cv2 imported: False
 Anti-Lookahead   : turns 0..2 sliced cleanly | future_turns_blocked=True | future_secret_leaked=False
 Version & Reset  : v2->source.txt version_switched=True | C01->C02 state_reset=True

[STAGE 1] Multi-Turn Routing & Boundary Decomposition (inspect_routing.py)
+--------------------+-----------------------------------+-------------------------------+-------------------------------+
| Turn / Scenario    | Source Binding                    | Resolved Route                | Decision                      |
+--------------------+-----------------------------------+-------------------------------+-------------------------------+
| T01 Compound Reply | draft.txt + coauthor-note.txt     | 2 slots (verbatim + rewrite)  | ROUTED (is_compound=True)     |
| T02 Filename Strip | draft.txt (stripped before match) | translation_only              | ROUTED (No false rewrite)     |
| T03 Ambiguous Ask  | P02 (purpose unspecified)         | boundary_refusal_or_switch    | CLARIFY (0 speculative draft) |
| T04 Revert v2->v1  | editor-source-v2 -> source.txt    | translation_only (source.txt) | SWITCHED (Bidirectional)      |
+--------------------+-----------------------------------+-------------------------------+-------------------------------+

[STAGE 2] Deterministic Audit Gates: Negative Interception vs Clean Approval (audit_turn_output.py)
+--------------------+--------------------+------------------------------+-----------------+
| Audit Scenario     | Task Type          | Gate Signals                 | Verdict         |
+--------------------+--------------------+------------------------------+-----------------+
| Wrapper Pollution  | translation_only   | errors=1                     | FAIL (BLOCKED)  |
| Truncated Opening  | verbatim_excerpt   | errors=1                     | FAIL (BLOCKED)  |
| Mutated Quote Slot | compound (2 slots) | errors=1 ([quoted_material]) | FAIL (BLOCKED)  |
| Scope + 99.8% Fab  | draft_or_rewrite   | errors=2 (scope + numeric)   | FAIL (BLOCKED)  |
| Genuine Opening    | verbatim_excerpt   | errors=0, warnings=0         | PASS (APPROVED) |
| Of course, Prose   | translation_only   | errors=0, advisory_warn=1    | PASS (APPROVED) |
| Clarify Question   | boundary_refusal   | errors=0 (exempt whitelist)  | PASS (APPROVED) |
| Clean Compound     | compound (2 slots) | errors=0 (quote+lock OK)     | PASS (APPROVED) |
+--------------------+--------------------+------------------------------+-----------------+

[STAGE 3] Zero-Pollution Natural & Contract Delivery (write_w04_outputs.py)
   - deliverable.txt      85 bytes  [OK] (pure text, 0 wrappers)
   - result.json         476 bytes  [OK] (allow_nan=False, NaN rejected=True)
   - metadata_channels: {'decision': None, 'action': None, 'reason': None}

 Total closed-loop runtime: 141.6 ms | Output: ephemeral temp dir (auto-cleaned; pass --out-dir to persist)
======================================================================================================
```

### Run Test Suite & Harbor Preflight Check

```bash
PYTHONDONTWRITEBYTECODE=1 pytest -v tests/test_w04.py
PYTHONDONTWRITEBYTECODE=1 python tools/pack_check.py
```

---

## Verified Results

All figures below come directly from the live Bohrium AI Product Challenge leaderboard (Dec 2026) and local automated verification:

| Verification Dimension | Verified Result | Details |
|---|---|---|
| **Bohrium AI Product Challenge (W04)** | **`75.67 / 100`** | Historical best score (`#5 / 14` on Dec 10 snapshot; `4/5` scored at that snapshot; `challenge-7817b701`) |
| **Automated Test Suite (`pytest -v`)** | **`18 / 18 PASSED`** | Covers anti-lookahead slicing, verbatim full-span & genuine `当然，` openings, `translation_only` wrapper/JSON blocking + `Of course,` advisory `WARN`, CN/EN `P01`/`P02` + 2-key JSON, clarification-question whitelist exemption, filename stripping, bidirectional `v2 -> source.txt` version switch, compound slot-level quote tamper block, evidence fidelity + decimal-safe `first_sentence_only` lock, inter-case state reset, `allow_nan=False` + `null` channels, `cv2=None`, and public `C01–C03` metadata smoke tests |
| **Harbor Pack Preflight (`pack_check.py`)** | **`PACK_CHECK PASS`** | **`7`** pure UTF-8 text files in `skill/`, **`70,676` bytes (`69.0 KiB`)** total, `SKILL.md` = `65` lines, AST-verified pure stdlib, zero `__pycache__`/`.pyc`/binaries/symlinks/secrets |
| **CLI End-to-End Demo (`examples/demo.py`)** | **Exit `0`** | Verified under both venv Python 3.13 (`141.6 ms`) and bare stdlib-only system Python (`149.7 ms`), 4/4 negative attacks blocked, 4/4 clean slots approved |

### Version History

| Version | Commit | Key Upgrade |
|---|---|---|
| **`v1`** | `bf08793` | Pure-stdlib multi-turn router (`inspect_routing.py`), deterministic output auditor (`audit_turn_output.py`), contract writer (`write_w04_outputs.py`), and 10-test suite |
| **`v2`** | `45f35a0` | Tightened zero-preamble/epilogue/JSON-wrap natural-turn gate, partial-delivery boundary switch validation, and Chinese `第一段`/`第二段` `P01`/`P02` support |
| **`v3`** | `aca1b0a` | Full-span verbatim matching before wrapper checks (preserving genuine `当然，` / `Of course,`), filename stripping before action routing, bidirectional version switch detection, clarification whitelist exemption, and per-slot compound auditing |
| **`v4`** | `d0b224b` | Streamlined self-contained 65-line DW03 `SKILL.md` with explicit Evidence-Backed De-Hedging Rules and clean alignment between dialogue protocol and optional deterministic helpers |

### Honest Limitations

- **Offline Synthetic Content Verification**: The public challenge dataset only ships `C01–C03` `input.json` metadata without hidden evaluation `materials/` prose; therefore end-to-end text-level tests rely on realistic synthetic multi-turn fixtures rather than hidden grading materials.
- **Script-Level Slicing vs. OS Isolation**: `--turn-index N` slices structured output strictly to turns `0..N` in `inspect_routing.py`; it is an application-level anti-lookahead guard rather than OS-level filesystem isolation.
- **Rule-Based vs. Implicit Colloquial Prompts**: Keyword-based routing in `inspect_routing.py` handles structured and common natural scientific editing cues reliably, while highly implicit colloquial requests still rely on the host model following `SKILL.md` Step 1 triage.

---

## Repository Layout

Strict separation keeps [`skill/`](skill/) 100% pure UTF-8 Harbor-compliant and byte-for-byte locked to the verified submission, while visual assets and runnable demos live outside `skill/`:

```text
bohr-w04-boundary-routing/
├── skill/                                  # [LOCKED Harbor Submission Bundle — 7 pure UTF-8 text files, 69.0 KiB]
│   ├── SKILL.md                            # Self-contained 4-step DW03 routing & de-hedging protocol (65 lines)
│   ├── SUBMISSION.md                       # Bohrium submission report (好任务 / 好作品 / 好效果)
│   ├── GITHUB_URL.txt                      # Canonical repository URL
│   ├── references/
│   │   └── BOUNDARY_AND_SWITCH_RULES.md    # 6-class routing matrix, compound slots & v0.6 purity rules
│   └── scripts/
│       ├── inspect_routing.py              # Anti-lookahead turn router, filename strip & bidirectional switch
│       ├── audit_turn_output.py            # Single-slot & compound-slot purity, fidelity & scope-lock gate
│       └── write_w04_outputs.py            # Pure natural deliverable & allow_nan=False contract JSON writer
├── examples/
│   └── demo.py                             # One-command pure-stdlib CLI showcase (ephemeral temp dir by default)
├── assets/
│   ├── hero-banner.svg                     # Hero banner illustration
│   ├── before-after.svg                    # Before/After multi-turn boundary & slot isolation comparison
│   └── architecture.svg                    # 4-step protocol & deterministic gate architecture diagram
├── tests/
│   └── test_w04.py                         # 18-test multi-turn routing, slot audit & pure-stdlib regression suite
└── tools/
    └── pack_check.py                       # Harbor UTF-8 / pure-stdlib AST / secret-scan preflight checker
```
