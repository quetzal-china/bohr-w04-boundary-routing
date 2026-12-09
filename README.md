# Bohr W04: Scientific Writing Boundary Recognition & Task Switching (`challenge-7817b701`)

Pure Python stdlib closed-loop skill for multi-turn scientific writing routing: strict anti-lookahead turn parsing, verbatim/translation-only zero-pollution gates, `P01`/`P02` dual-segment traceability, draft/rewrite fidelity & first-sentence locks, and cross-case state reset.

## Layout
- [`skill/`](skill/) — Submission-ready pure UTF-8 text Skill package (`SKILL.md`, `SUBMISSION.md`, `GITHUB_URL.txt`, `references/BOUNDARY_AND_SWITCH_RULES.md`, `scripts/*.py`)
- [`tests/test_w04.py`](tests/test_w04.py) — 10-test multi-turn routing & anti-pollution regression suite
- [`tools/pack_check.py`](tools/pack_check.py) — Pure-text & stdlib preflight verifier
