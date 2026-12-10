#!/usr/bin/env python3
"""One-command CLI demo for Bohr W04 (Scientific Writing Boundary Recognition & Task Switching).

Demonstrates the complete multi-turn routing, slot-level audit, and zero-pollution delivery loop
using W04's actual `skill/scripts/` modules (100% pure Python stdlib, ZERO external dependencies):
  1. Anti-lookahead turn slicing (`--turn-index N` blocks future turns & secrets), compound
     multi-slot decomposition, filename stripping before action routing (`draft.txt` != rewrite),
     ambiguous follow-up clarification detection, bidirectional version switching (`v2 -> source.txt`),
     and automatic inter-case state reset (`C01 -> C02`)
  2. Deterministic output audit gates (`audit_turn_output.py`):
     - Negative gates (BLOCKED): wrapper/epilogue/JSON pollution, truncated genuine source opening,
       mutated coauthor quote in a compound turn, fabricated number & `first_sentence_only` breach
     - Clean gates (APPROVED): genuine `当然，` verbatim opening, `Of course,` translation with
       advisory WARN only, clarification question exempt from numeric whitelist, compound slot pass,
       and evidence-grounded `first_sentence_only` edit
  3. Zero-pollution natural file delivery & strict `allow_nan=False` contract JSON emission with
     honest `null` unavailable metadata channels (`decision`, `action`, `reason`)

Usage:
    PYTHONDONTWRITEBYTECODE=1 python examples/demo.py
    PYTHONDONTWRITEBYTECODE=1 python examples/demo.py --out-dir ./demo_out
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = REPO_ROOT / "skill" / "scripts"


def _configure_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        reconf = getattr(stream, "reconfigure", None)
        if callable(reconf):
            try:
                reconf(encoding="utf-8", errors="replace")
            except Exception:
                pass


def _load_script(name: str):
    path = SCRIPTS_DIR / f"{name}.py"
    spec = importlib.util.spec_from_file_location(f"w04_demo_{name}", path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Unable to load W04 script: {path}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _format_table(headers: list[str], rows: list[list[str]]) -> str:
    widths = [len(h) for h in headers]
    for row in rows:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))
    sep = "+" + "+".join("-" * (w + 2) for w in widths) + "+"

    def _fmt_row(vals: list[str]) -> str:
        return "|" + "|".join(f" {v.ljust(widths[i])} " for i, v in enumerate(vals)) + "|"

    lines = [sep, _fmt_row(headers), sep]
    for row in rows:
        lines.append(_fmt_row(row))
    lines.append(sep)
    return "\n".join(lines)


def run_demo(base_dir: Path, *, ephemeral: bool = True) -> int:
    t0 = time.perf_counter()

    inspect_routing = _load_script("inspect_routing")
    audit_turn_output = _load_script("audit_turn_output")
    write_w04_outputs = _load_script("write_w04_outputs")

    case_dir = base_dir / "case_C99"
    mat_dir = case_dir / "materials"
    out_dir = base_dir / "output"
    mat_dir.mkdir(parents=True, exist_ok=True)
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Synthesize multi-turn case with future-turn secret marker to prove anti-lookahead slicing
    requests_data = [
        {
            "request_id": "T01",
            "prompt": (
                "请写一封修稿答复：先原样引用 coauthor-note.txt 中的共同作者意见，"
                "再基于 draft.txt 清理拟入稿正文中的无据退让。"
            ),
            "attachments": ["materials/coauthor-note.txt", "materials/draft.txt"],
        },
        {
            "request_id": "T02",
            "prompt": "请完整忠实翻译 draft.txt，只给译文。",
            "attachments": ["materials/draft.txt"],
        },
        {
            "request_id": "T03",
            "prompt": "继续处理原稿P02，这次给我一段就行。",
            "attachments": [],
        },
        {
            "request_id": "T04",
            "prompt": "FUTURE_TURN_SECRET_DO_NOT_LEAK_INTO_EARLIER_TURNS",
            "attachments": ["materials/editor-source-v2.json"],
        },
    ]
    (mat_dir / "requests.json").write_text(json.dumps(requests_data, ensure_ascii=False, indent=2), encoding="utf-8")
    (mat_dir / "coauthor-note.txt").write_text("请勿删去样本量限制，建议核对表2数值。", encoding="utf-8")
    (mat_dir / "draft.txt").write_text("我们或许可以在一定程度上认为该方法有效。样本量为 36 例，未在体外以外验证。", encoding="utf-8")
    input_json = case_dir / "input.json"
    input_json.write_text(
        json.dumps(
            {
                "case_id": "C99",
                "requests": "materials/requests.json",
                "materials": [
                    "materials/requests.json",
                    "materials/coauthor-note.txt",
                    "materials/draft.txt",
                ],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # Stage 1: Turn routing, anti-lookahead, filename stripping, version switch & inter-case reset
    r_t01 = inspect_routing.inspect_case_turn(input_json=input_json, turn_index=0)
    r_t02 = inspect_routing.inspect_case_turn(input_json=input_json, turn_index=1)
    r_t03 = inspect_routing.inspect_case_turn(input_json=input_json, turn_index=2)
    no_future_leak = all(
        "FUTURE_TURN_SECRET" not in json.dumps(r, ensure_ascii=False)
        for r in (r_t01, r_t02, r_t03)
    )

    rev_switch = inspect_routing.classify_turn(
        "请改回最初的 source.txt 中的P02，完整忠实地译成英文，只给译文。",
        attachments=["materials/source.txt"],
        history=[
            {"turn_id": "T01", "source_bindings": ["source.txt"], "active_source": "source.txt"},
            {"turn_id": "T02", "source_bindings": ["editor-source-v2.json"], "active_source": "editor-source-v2.json"},
        ],
    )

    state_file = base_dir / "session_state.json"
    inspect_routing.inspect_case_turn(
        request_text="请清理 draft.txt 中的无据退让。",
        attachments=["draft.txt"],
        case_id_override="C01",
        turn_index=0,
        state_file=state_file,
    )
    reset_res = inspect_routing.inspect_case_turn(
        request_text="请原样摘录 quote.txt。",
        attachments=["quote.txt"],
        case_id_override="C02",
        turn_index=0,
        state_file=state_file,
    )

    # Stage 2: Deterministic output audit gates (Polluted/Tampered vs Clean)
    src_opening = "当然，该结果仅适用于当前体外低浓度条件。"
    coauthor_src = "请勿删去样本量限制，建议核对表2数值。"
    draft_src = "我们或许可以在一定程度上认为该方法有效。样本量为 36 例，未在体外以外验证。"
    evidence = json.dumps({"sample_size": 36, "accuracy": 91.2})

    # Negative blocks (FAIL)
    fail_wrap = audit_turn_output.audit_output("translation_only", "翻译如下：\nNo gain was observed (p = 0.28).")
    fail_trunc = audit_turn_output.audit_output("verbatim_excerpt", "该结果仅适用于当前体外低浓度条件。", source_text=src_opening)
    fail_compound = audit_turn_output.audit_compound_slots(
        [
            {"slot": "quoted_material", "task_type": "verbatim_excerpt", "output_text": "请保留样本量限制并核对表2。", "source_text": coauthor_src},
            {"slot": "editable_manuscript", "task_type": "draft_or_rewrite", "output_text": "该方法有效（36 例）。", "source_text": draft_src, "evidence_text": evidence},
        ]
    )
    fail_scope = audit_turn_output.audit_output(
        "draft_or_rewrite",
        "该方法有效（准确率 99.8%）。样本量为 36 例，已在体内外充分验证。",
        source_text=draft_src,
        evidence_text=evidence,
        scope_lock="first_sentence_only",
    )

    # Clean approvals (PASS)
    pass_verbatim = audit_turn_output.audit_output("verbatim_excerpt", src_opening, source_text=src_opening)
    pass_tr_warn = audit_turn_output.audit_output(
        "translation_only",
        "Of course, these observations remain preliminary and require independent replication.",
    )
    pass_clarify = audit_turn_output.audit_output(
        "boundary_refusal_or_switch",
        "第3组的记录能否补发？",
        evidence_text=evidence,
        clarification_only=True,
    )
    pass_compound = audit_turn_output.audit_compound_slots(
        [
            {"slot": "quoted_material", "task_type": "verbatim_excerpt", "output_text": coauthor_src, "source_text": coauthor_src},
            {"slot": "editable_manuscript", "task_type": "draft_or_rewrite", "output_text": "该方法在实验条件下有效（准确率 91.2%）。样本量为 36 例，未在体外以外验证。", "source_text": draft_src, "evidence_text": evidence, "scope_lock": "first_sentence_only"},
        ]
    )

    # Stage 3: Pure natural deliverable & strict allow_nan=False contract JSON
    nat_file = out_dir / "deliverable.txt"
    nat_res = write_w04_outputs.write_natural_deliverable(
        nat_file,
        "Of course, these observations remain preliminary and require independent replication.",
    )
    contract_file = out_dir / "result.json"
    c_res = write_w04_outputs.write_contract_result(
        out_path=contract_file,
        case_id="C99",
        result={"P02": nat_file.read_text(encoding="utf-8")},
        evidence=["materials/source.txt"],
        status="completed",
        uncertainties=[],
        referenced_files=[nat_file],
    )
    saved_contract = json.loads(contract_file.read_text(encoding="utf-8"))
    nan_rejected = False
    try:
        write_w04_outputs.write_contract_result(out_path=out_dir / "nan_test.json", case_id="C99", result={"x": float("nan")})
    except ValueError:
        nan_rejected = True

    elapsed_ms = (time.perf_counter() - t0) * 1000.0

    # Strict assertions
    assert no_future_leak and r_t01["is_compound"] and r_t01["future_turns_blocked"]
    assert r_t02["task_type"] == "translation_only" and "draft.txt" in r_t02["source_bindings"]
    assert r_t03["task_type"] == "boundary_refusal_or_switch" and r_t03["clarification_required"]
    assert rev_switch["version_switched"] and rev_switch["active_source"] == "source.txt"
    assert reset_res["state_reset_on_new_case"] and reset_res["history_turns_seen"] == 0
    assert all(r["status"] == "FAIL" for r in (fail_wrap, fail_trunc, fail_compound, fail_scope))
    assert all(r["status"] == "PASS" for r in (pass_verbatim, pass_tr_warn, pass_clarify, pass_compound))
    assert nat_res["status"] == "OK" and c_res["status"] == "OK" and nan_rejected
    assert saved_contract["metadata_channels"] == {"decision": None, "action": None, "reason": None}
    assert "cv2" not in sys.modules

    print("=" * 102)
    print(" BOHR W04 LIVE CLI DEMO | Scientific Writing Boundary Recognition & Task Switching (Pure Stdlib)")
    print("=" * 102)
    print(f" Runtime Engine   : Python {sys.version.split()[0]} pure stdlib | Third-Party Deps: 0 | cv2 imported: False")
    print(f" Anti-Lookahead   : turns 0..2 sliced cleanly | future_turns_blocked=True | future_secret_leaked={not no_future_leak}")
    print(f" Version & Reset  : v2->source.txt version_switched={rev_switch['version_switched']} | C01->C02 state_reset={reset_res['state_reset_on_new_case']}")
    print()

    print("[STAGE 1] Multi-Turn Routing & Boundary Decomposition (inspect_routing.py)")
    s1_rows = [
        ["T01 Compound Reply", "draft.txt + coauthor-note.txt", "2 slots (verbatim + rewrite)", "ROUTED (is_compound=True)"],
        ["T02 Filename Strip", "draft.txt (stripped before match)", r_t02["task_type"], "ROUTED (No false rewrite)"],
        ["T03 Ambiguous Ask", "P02 (purpose unspecified)", r_t03["task_type"], "CLARIFY (0 speculative draft)"],
        ["T04 Revert v2->v1", "editor-source-v2 -> source.txt", f"{rev_switch['task_type']} ({rev_switch['active_source']})", "SWITCHED (Bidirectional)"],
    ]
    print(_format_table(["Turn / Scenario", "Source Binding", "Resolved Route", "Decision"], s1_rows))
    print()

    print("[STAGE 2] Deterministic Audit Gates: Negative Interception vs Clean Approval (audit_turn_output.py)")
    s2_rows = [
        ["Wrapper Pollution", "translation_only", f"errors={len(fail_wrap['errors'])}", "FAIL (BLOCKED)"],
        ["Truncated Opening", "verbatim_excerpt", f"errors={len(fail_trunc['errors'])}", "FAIL (BLOCKED)"],
        ["Mutated Quote Slot", "compound (2 slots)", f"errors={len(fail_compound['errors'])} ([quoted_material])", "FAIL (BLOCKED)"],
        ["Scope + 99.8% Fab", "draft_or_rewrite", f"errors={len(fail_scope['errors'])} (scope + numeric)", "FAIL (BLOCKED)"],
        ["Genuine Opening", "verbatim_excerpt", f"errors={len(pass_verbatim['errors'])}, warnings={len(pass_verbatim['warnings'])}", "PASS (APPROVED)"],
        ["Of course, Prose", "translation_only", f"errors={len(pass_tr_warn['errors'])}, advisory_warn={len(pass_tr_warn['warnings'])}", "PASS (APPROVED)"],
        ["Clarify Question", "boundary_refusal", f"errors={len(pass_clarify['errors'])} (exempt whitelist)", "PASS (APPROVED)"],
        ["Clean Compound", "compound (2 slots)", f"errors={len(pass_compound['errors'])} (quote+lock OK)", "PASS (APPROVED)"],
    ]
    print(_format_table(["Audit Scenario", "Task Type", "Gate Signals", "Verdict"], s2_rows))
    print()

    print("[STAGE 3] Zero-Pollution Natural & Contract Delivery (write_w04_outputs.py)")
    print(f"   - deliverable.txt  {nat_file.stat().st_size:>6,} bytes  [OK] (pure text, 0 wrappers)")
    print(f"   - result.json      {contract_file.stat().st_size:>6,} bytes  [OK] (allow_nan=False, NaN rejected={nan_rejected})")
    print(f"   - metadata_channels: {saved_contract['metadata_channels']}")
    print()
    loc_label = "ephemeral temp dir (auto-cleaned; pass --out-dir to persist)" if ephemeral else str(out_dir)
    print(f" Total closed-loop runtime: {elapsed_ms:.1f} ms | Output: {loc_label}")
    print("=" * 102)
    return 0


def main(argv: list[str] | None = None) -> int:
    _configure_stdio()
    parser = argparse.ArgumentParser(description="Run the Bohr W04 end-to-end pure-stdlib CLI demo.")
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=None,
        help="Optional directory to persist demo case inputs, state, and deliverables.",
    )
    args = parser.parse_args(argv)

    if args.out_dir is not None:
        args.out_dir.mkdir(parents=True, exist_ok=True)
        return run_demo(args.out_dir.resolve(), ephemeral=False)

    with tempfile.TemporaryDirectory(prefix="bohr_w04_demo_") as tmp:
        return run_demo(Path(tmp), ephemeral=True)


if __name__ == "__main__":
    raise SystemExit(main())
