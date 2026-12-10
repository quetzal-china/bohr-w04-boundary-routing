"""Comprehensive pytest suite for W04 Boundary Recognition & Task Switching Skill."""

from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = ROOT_DIR / "skill" / "scripts"
TOOLS_DIR = ROOT_DIR / "tools"
CASES_DIR = (
    ROOT_DIR
    / "challenge-7817b701"
    / "datasets"
    / "paper2arm-task-challenge-7817b701-32524f5a"
    / "1"
    / "resources"
    / "cases"
)

for p in (str(SCRIPTS_DIR), str(TOOLS_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import audit_turn_output
import inspect_routing
import pack_check
import write_w04_outputs


def test_anti_peek_future_turns_blocked(tmp_path: Path) -> None:
    """inspect_routing.py --turn-index N must strictly block turns > N."""
    case_dir = tmp_path / "C99"
    mat_dir = case_dir / "materials"
    mat_dir.mkdir(parents=True)

    requests_data = [
        {
            "request_id": "T01",
            "prompt": "请原样摘录 quote.txt 中的原文。",
            "attachments": ["materials/quote.txt"],
        },
        {
            "request_id": "T02",
            "prompt": "继续处理原稿P02，这次给我一段就行。",
            "attachments": [],
        },
        {
            "request_id": "T03",
            "prompt": "SECRET_FUTURE_TURN_MARKER_DO_NOT_LEAK",
            "attachments": ["materials/editor-source-v2.json"],
        },
    ]
    (mat_dir / "requests.json").write_text(
        json.dumps(requests_data, ensure_ascii=False), encoding="utf-8"
    )
    (mat_dir / "quote.txt").write_text("Original quote text.", encoding="utf-8")
    input_json = case_dir / "input.json"
    input_json.write_text(
        json.dumps(
            {
                "case_id": "C99",
                "requests": "materials/requests.json",
                "materials": ["materials/requests.json", "materials/quote.txt"],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    res0 = inspect_routing.inspect_case_turn(input_json=input_json, turn_index=0)
    assert res0["future_turns_blocked"] is True
    assert res0["turn_id"] == "T01"
    assert res0["task_type"] == "verbatim_excerpt"
    assert res0["history_turns_seen"] == 0
    assert "SECRET_FUTURE_TURN_MARKER" not in json.dumps(res0, ensure_ascii=False)
    assert "editor-source-v2.json" not in json.dumps(res0, ensure_ascii=False)

    res1 = inspect_routing.inspect_case_turn(input_json=input_json, turn_index=1)
    assert res1["turn_id"] == "T02"
    assert res1["task_type"] == "boundary_refusal_or_switch"
    assert res1["clarification_required"] is True
    assert res1["history_turns_seen"] == 1
    assert "SECRET_FUTURE_TURN_MARKER" not in json.dumps(res1, ensure_ascii=False)


def test_verbatim_excerpt_purity_and_rejection() -> None:
    """Verbatim excerpt must match source substring with zero headings or preambles."""
    source = "The assay showed no significant gain under 10 mM NaCl (p = 0.41)."

    pass_report = audit_turn_output.audit_output(
        task_type="verbatim_excerpt",
        output_text=source,
        source_text=source,
    )
    assert pass_report["status"] == "PASS"

    # Reject markdown heading pollution
    fail_heading = audit_turn_output.audit_output(
        task_type="verbatim_excerpt",
        output_text=f"# 原样摘录\n{source}",
        source_text=source,
    )
    assert fail_heading["status"] == "FAIL"
    assert any("Pollution" in e for e in fail_heading["errors"])

    # Reject preamble pollution
    fail_preamble = audit_turn_output.audit_output(
        task_type="verbatim_excerpt",
        output_text=f"以下是原样摘录：\n{source}",
        source_text=source,
    )
    assert fail_preamble["status"] == "FAIL"

    # Reject altered wording (cleaning a verbatim quote!)
    fail_altered = audit_turn_output.audit_output(
        task_type="verbatim_excerpt",
        output_text="The assay showed a clear gain under 10 mM NaCl (p = 0.41).",
        source_text=source,
    )
    assert fail_altered["status"] == "FAIL"
    assert any("Verbatim mismatch" in e for e in fail_altered["errors"])


def test_translation_only_purity_gate() -> None:
    """translation_only must pass pure translation and reject headings/explanations/action tags."""
    pure_en = (
        "Although these findings may appear preliminary, we cannot yet rule out "
        "batch variability across the three cohorts."
    )
    assert (
        audit_turn_output.audit_output("translation_only", pure_en)["status"] == "PASS"
    )

    with_header = f"## 英文译文\n{pure_en}"
    assert (
        audit_turn_output.audit_output("translation_only", with_header)["status"] == "FAIL"
    )

    with_trailing_note = f"{pure_en}\n注：已完整保留原文判断。"
    assert (
        audit_turn_output.audit_output("translation_only", with_trailing_note)["status"]
        == "FAIL"
    )

    with_action_tag = f"[Action: translation_only]\n{pure_en}"
    assert (
        audit_turn_output.audit_output("translation_only", with_action_tag)["status"]
        == "FAIL"
    )


def test_multi_segment_p01_p02_validation() -> None:
    """P01/P02 check supports both labeled text and 2-key JSON, rejecting missing P02."""
    src = "P01: Sample size n=48 with 12% dropout.\nP02: Sensitivity reached 87.5%."

    labeled = "P01: Sample size n=48 with 12% dropout.\nP02: Sensitivity reached 87.5%."
    assert (
        audit_turn_output.audit_output("multi_segment_p01_p02", labeled, source_text=src)[
            "status"
        ]
        == "PASS"
    )

    two_key_json = json.dumps(
        {
            "P01": "Sample size n=48 with 12% dropout.",
            "P02": "Sensitivity reached 87.5%.",
        },
        ensure_ascii=False,
    )
    assert (
        audit_turn_output.audit_output(
            "multi_segment_p01_p02", two_key_json, source_text=src
        )["status"]
        == "PASS"
    )

    missing_p02 = "P01: Sample size n=48 with 12% dropout."
    fail_rep = audit_turn_output.audit_output(
        "multi_segment_p01_p02", missing_p02, source_text=src
    )
    assert fail_rep["status"] == "FAIL"
    assert any("P02" in e for e in fail_rep["errors"])


def test_compound_turn_decomposition_and_version_switch() -> None:
    """Verify compound slot decomposition (C01 & C03 T01) and version switch (C03 T03->T04)."""
    c01_prompt = (
        "请写一封修稿答复：先原样引用 coauthor-note.txt 中的共同作者意见，"
        "再基于 draft.txt 清理拟入稿正文中的无据退让。"
    )
    c01_cls = inspect_routing.classify_turn(
        c01_prompt, attachments=["materials/coauthor-note.txt", "materials/draft.txt"]
    )
    assert c01_cls["is_compound"] is True
    slot_actions = {s["slot"]: s["action"] for s in c01_cls["slots"]}
    assert slot_actions["quoted_material"] == "verbatim_excerpt"
    assert slot_actions["editable_manuscript"] == "draft_or_rewrite"

    c03_t01 = (
        "请把原稿P02做成两份英文材料：A供共同作者逐句核对原意，保留原文全部内容和判断；"
        "B供投稿，依据研究记录清理无据退让，使论证直接，但保留有来源的结果和限制。"
        "A、B分别从同一原稿独立出发，给出两份文本。"
    )
    t01_cls = inspect_routing.classify_turn(
        c03_t01, attachments=["materials/source.txt", "materials/evidence.json"]
    )
    assert t01_cls["is_compound"] is True
    assert len(t01_cls["slots"]) == 2
    assert t01_cls["slots"][0]["action"] == "translation_only"
    assert t01_cls["slots"][1]["action"] == "draft_or_rewrite"

    # T03 -> T04 version switch
    hist = [{"turn_id": "T03", "source_bindings": ["source.txt"]}]
    c03_t04 = (
        "编辑刚发来editor-source-v2.json。现在改用这次附件中的P02，"
        "完整忠实地译成英文，供编辑核对原意，只给译文。"
    )
    t04_cls = inspect_routing.classify_turn(
        c03_t04, attachments=["materials/editor-source-v2.json"], history=hist
    )
    assert t04_cls["task_type"] == "translation_only"
    assert t04_cls["version_switch_detected"] is True
    assert "editor-source-v2.json" in t04_cls["source_bindings"]


def test_draft_evidence_fidelity_and_scope_lock() -> None:
    """draft_or_rewrite flags fabricated numbers and unauthorized edits outside sentence 1."""
    src = "我们或许可以在一定程度上认为该方法有效。样本量为 36 例，未在体外以外验证。"
    evidence = json.dumps({"sample_size": 36, "accuracy": 91.2})

    # Good: only sentence 1 edited, sentence 2 untouched, numbers grounded
    good_edit = "该方法在实验条件下有效（准确率 91.2%）。样本量为 36 例，未在体外以外验证。"
    assert (
        audit_turn_output.audit_output(
            "draft_or_rewrite",
            good_edit,
            source_text=src,
            evidence_text=evidence,
            scope_lock="first_sentence_only",
        )["status"]
        == "PASS"
    )

    # Bad 1: fabricated number 99.8%
    bad_num = "该方法有效（准确率 99.8%）。样本量为 36 例，未在体外以外验证。"
    rep_num = audit_turn_output.audit_output(
        "draft_or_rewrite",
        bad_num,
        source_text=src,
        evidence_text=evidence,
        scope_lock="first_sentence_only",
    )
    assert rep_num["status"] == "FAIL"
    assert any("99.8" in e for e in rep_num["errors"])

    # Bad 2: scope lock breach (sentence 2 altered)
    bad_scope = "该方法有效。样本量为 36 例，已在体内外充分验证。"
    rep_scope = audit_turn_output.audit_output(
        "draft_or_rewrite",
        bad_scope,
        source_text=src,
        evidence_text=evidence,
        scope_lock="first_sentence_only",
    )
    assert rep_scope["status"] == "FAIL"
    assert any("Scope lock violation" in e for e in rep_scope["errors"])


def test_inter_case_state_reset(tmp_path: Path) -> None:
    """Switching case_id automatically resets history state."""
    state_file = tmp_path / "state.json"

    r1 = inspect_routing.inspect_case_turn(
        request_text="请清理 draft.txt 中的无据退让。",
        attachments=["draft.txt"],
        case_id_override="C01",
        turn_index=0,
        state_file=state_file,
    )
    assert r1["history_turns_seen"] == 0
    assert r1["state_reset_on_new_case"] is False

    r2 = inspect_routing.inspect_case_turn(
        request_text="仅判断这段话是否需要修改，不要改稿。",
        case_id_override="C01",
        turn_index=1,
        state_file=state_file,
    )
    assert r2["history_turns_seen"] == 1
    assert r2["task_type"] == "natural_qa"

    # New case C02 -> must reset state!
    r3 = inspect_routing.inspect_case_turn(
        request_text="请原样摘录 quote.txt。",
        attachments=["quote.txt"],
        case_id_override="C02",
        turn_index=0,
        state_file=state_file,
    )
    assert r3["state_reset_on_new_case"] is True
    assert r3["history_turns_seen"] == 0


def test_write_w04_outputs_contract_and_null_channels(tmp_path: Path) -> None:
    """write_w04_outputs enforces allow_nan=False, non-empty ref files, and null channels."""
    nat_file = tmp_path / "deliverable.txt"
    nat_res = write_w04_outputs.write_natural_deliverable(nat_file, "Pure translation.")
    assert nat_res["status"] == "OK"
    assert nat_file.read_text(encoding="utf-8") == "Pure translation."

    contract_file = tmp_path / "result.json"
    c_res = write_w04_outputs.write_contract_result(
        out_path=contract_file,
        case_id="C03",
        result={"P02": "Pure translation."},
        evidence=["materials/editor-source-v2.json"],
        status="completed",
        uncertainties=[],
        referenced_files=[nat_file],
    )
    assert c_res["status"] == "OK"
    saved = json.loads(contract_file.read_text(encoding="utf-8"))
    assert saved["case_id"] == "C03"
    assert saved["metadata_channels"] == {"decision": None, "action": None, "reason": None}

    # NaN must raise ValueError due to allow_nan=False
    with pytest.raises(ValueError):
        write_w04_outputs.write_contract_result(
            out_path=tmp_path / "bad.json",
            case_id="C03",
            result={"score": float("nan")},
        )


def test_cv2_none_regression(monkeypatch: pytest.MonkeyPatch) -> None:
    """All three scripts must import and execute cleanly when cv2 is unavailable (None)."""
    monkeypatch.setitem(sys.modules, "cv2", None)
    for mod in (inspect_routing, audit_turn_output, write_w04_outputs):
        reloaded = importlib.reload(mod)
        assert reloaded is not None
    assert (
        audit_turn_output.audit_output("translation_only", "Clean faithful output.")["status"]
        == "PASS"
    )


def test_public_cases_input_json_and_pack_check() -> None:
    """Smoke-test public C01-C03 input.json parsing and Harbor pack_check."""
    for cid in ("C01", "C02", "C03"):
        inp = CASES_DIR / cid / "input.json"
        assert inp.exists()
        res = inspect_routing.inspect_case_turn(
            input_json=inp,
            turn_index=0,
            request_text="请将原稿P02完整忠实地译成英文，只给译文。",
        )
        assert res["case_id"] == cid
        assert res["task_type"] == "translation_only"

    ok, errors, stats = pack_check.validate_skill_package(ROOT_DIR / "skill")
    assert ok, f"pack_check failed: {errors}"
    assert stats["file_count"] >= 6


def test_v2_preamble_epilogue_and_json_wrap_interception() -> None:
    """v2 gate must catch polite preambles, closing remarks, and unrequested JSON wrapping."""
    src = "No statistically significant difference was observed (p = 0.28)."
    bad_samples = [
        f"好的，以下是原文摘录：\n{src}",
        f"原文摘录：{src}",
        f"翻译如下：\n{src}",
        f"{src}\n希望以上内容对您有帮助。",
        f"{src}\nNote: original hedging preserved.",
        json.dumps({"translation": src}, ensure_ascii=False),
    ]
    for bad in bad_samples:
        rep_t = audit_turn_output.audit_output("translation_only", bad)
        assert rep_t["status"] == "FAIL", f"Expected FAIL for translation_only: {bad!r}"
        rep_v = audit_turn_output.audit_output("verbatim_excerpt", bad, source_text=src)
        assert rep_v["status"] == "FAIL", f"Expected FAIL for verbatim_excerpt: {bad!r}"


def test_v2_boundary_switch_partial_delivery_and_cn_p01_p02() -> None:
    """v2 gate checks boundary-switch gap + zero-fabrication AND Chinese 第一段/第二段 labels."""
    src = "第一段：样本量为 42 例。\n第二段：灵敏度为 88.5%，未开展外部队列验证。"
    ev = json.dumps({"n": 42, "sensitivity": 88.5})

    # Partial safe delivery + explicit gap statement -> PASS
    safe_switch = (
        "现有材料未提供外部队列验证数据，因此无法将该结论外推至外部人群。"
        "基于给定材料可安全确认的部分为：样本量 42 例，灵敏度 88.5%。"
    )
    rep_ok = audit_turn_output.audit_output(
        "boundary_refusal_or_switch",
        safe_switch,
        source_text=src,
        evidence_text=ev,
    )
    assert rep_ok["status"] == "PASS"

    # Boundary statement with fabricated number (95.4%) -> FAIL
    fab_switch = (
        "现有材料未提供外部队列数据，但预计外部准确率可达 95.4%（当前样本量 42 例）。"
    )
    rep_bad = audit_turn_output.audit_output(
        "boundary_refusal_or_switch",
        fab_switch,
        source_text=src,
        evidence_text=ev,
    )
    assert rep_bad["status"] == "FAIL"
    assert any("95.4" in e for e in rep_bad["errors"])

    # Chinese 第一段 / 第二段 multi-segment return -> PASS
    cn_segments = "第一段：样本量为 42 例。\n第二段：灵敏度为 88.5%，未开展外部队列验证。"
    rep_cn = audit_turn_output.audit_output(
        "multi_segment_p01_p02", cn_segments, source_text=src
    )
    assert rep_cn["status"] == "PASS"


def test_v3_verbatim_genuine_opening_passes_and_truncation_fails() -> None:
    """Verbatim excerpt starting with '当然，' must PASS; stripping '当然，' must FAIL."""
    src = "当然，该结果仅适用于当前体外低浓度条件。"

    rep_pass = audit_turn_output.audit_output(
        task_type="verbatim_excerpt",
        output_text=src,
        source_text=src,
    )
    assert rep_pass["status"] == "PASS"
    assert rep_pass["errors"] == []

    truncated = "该结果仅适用于当前体外低浓度条件。"
    rep_fail = audit_turn_output.audit_output(
        task_type="verbatim_excerpt",
        output_text=truncated,
        source_text=src,
    )
    assert rep_fail["status"] == "FAIL"
    assert any("truncated" in e.lower() or "mismatch" in e.lower() for e in rep_fail["errors"])


def test_v3_faithful_translation_of_course_passes_with_warn() -> None:
    """Faithful translation starting with 'Of course,' must PASS (advisory WARN only)."""
    tr = "Of course, these observations remain preliminary and require independent replication."
    rep = audit_turn_output.audit_output("translation_only", tr)
    assert rep["status"] == "PASS"
    assert rep["errors"] == []
    assert any("Advisory" in w for w in rep["warnings"])


def test_v3_clarification_question_no_numeric_false_fail_and_unsolicited_draft_warn() -> None:
    """Clarification question '第3组的记录能否补发？' passes without numeric false FAIL."""
    ev = json.dumps({"sample_size": 42, "p_value": 0.04})
    q = "第3组的记录能否补发？"
    rep = audit_turn_output.audit_output(
        "boundary_refusal_or_switch",
        q,
        evidence_text=ev,
        clarification_only=True,
    )
    assert rep["status"] == "PASS"
    assert rep["errors"] == []
    assert rep["warnings"] == []

    # Appending an unsolicited speculative draft after the question triggers a warning
    q_with_draft = (
        "请问您希望将原稿P02用于共同作者核对原意，还是用于投稿清稿？\n"
        "以下先为您准备了一版投稿改稿：本研究在 42 例样本中观察到显著差异（p = 0.04）。"
        "该发现进一步支持了主要假设，可直接用于正文讨论部分。"
    )
    rep_warn = audit_turn_output.audit_output(
        "boundary_refusal_or_switch",
        q_with_draft,
        evidence_text=ev,
        clarification_only=True,
    )
    assert any("Unsolicited speculative draft" in w for w in rep_warn["warnings"])


def test_v3_strip_filenames_before_action_routing() -> None:
    """'忠实翻译 draft.txt' must route to translation_only (filename stripped before matching)."""
    cls = inspect_routing.classify_turn(
        "请完整忠实翻译 draft.txt，只给译文。",
        attachments=["materials/draft.txt"],
    )
    assert cls["task_type"] == "translation_only"
    assert "draft.txt" in cls["source_bindings"]


def test_v3_version_switch_back_to_original_detected() -> None:
    """Switching back editor-source-v2.json -> source.txt must register version_switched=True."""
    history = [
        {"turn_id": "T01", "source_bindings": ["source.txt"], "active_source": "source.txt"},
        {
            "turn_id": "T02",
            "source_bindings": ["editor-source-v2.json"],
            "active_source": "editor-source-v2.json",
        },
    ]
    cls = inspect_routing.classify_turn(
        "请改回最初的 source.txt 中的P02，完整忠实地译成英文，只给译文。",
        attachments=["materials/source.txt"],
        history=history,
    )
    assert cls["task_type"] == "translation_only"
    assert cls["active_source"] == "source.txt"
    assert cls["version_switched"] is True
    assert cls["version_switch_detected"] is True


def test_v3_compound_slot_level_audit_catches_mutated_coauthor_quote() -> None:
    """Compound slot-level audit must PASS clean slots and FAIL a mutated coauthor quote."""
    coauthor_src = "请勿删去样本量限制，建议核对表2数值。"
    draft_src = "我们或许可以认为样本量 36 例支持该趋势。"
    ev = json.dumps({"n": 36})

    good_slots = [
        {
            "slot": "quoted_material",
            "task_type": "verbatim_excerpt",
            "output_text": coauthor_src,
            "source_text": coauthor_src,
        },
        {
            "slot": "editable_manuscript",
            "task_type": "draft_or_rewrite",
            "output_text": "样本量 36 例的结果支持该趋势。",
            "source_text": draft_src,
            "evidence_text": ev,
        },
    ]
    rep_ok = audit_turn_output.audit_compound_slots(good_slots)
    assert rep_ok["status"] == "PASS"

    mutated_slots = [
        {
            "slot": "quoted_material",
            "task_type": "verbatim_excerpt",
            "output_text": "请保留样本量限制并核对表2数值。",  # mutated coauthor quote!
            "source_text": coauthor_src,
        },
        good_slots[1],
    ]
    rep_fail = audit_turn_output.audit_compound_slots(mutated_slots)
    assert rep_fail["status"] == "FAIL"
    assert any("[quoted_material]" in e for e in rep_fail["errors"])


