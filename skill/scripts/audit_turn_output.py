#!/usr/bin/env python3
"""W04 Deterministic Turn Output Audit Gate (v3).

Pure Python standard library only. Validates candidate turn outputs against
Natural Task Output Contract v0.6 and W04 boundary rules:
- verbatim_excerpt: compares against full requested source span FIRST (so genuine source
  openings like '当然，' pass and truncated excerpts fail), then checks added LLM wrappers.
- translation_only: hard FAIL on added LLM wrappers/headings/fences/tags/JSON wrap;
  downgrades ambiguous prose openings (like 'Of course,') to advisory WARN.
- multi_segment_p01_p02: supports P01/P02, 第一段/第二段, Paragraph 1/2, and 2-key JSON.
- draft_or_rewrite: numeric/evidence fidelity + local scope lock (first_sentence_only).
- boundary_refusal_or_switch: skips numeric whitelist on clarification questions; warns/flags
  unsolicited drafts on clarification-only turns; checks numeric fidelity on non-clarification refusals.
- compound turns: audits verbatim quote slot and editable body slot SEPARATELY.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


# Hard LLM wrappers (never legitimate raw output for pure verbatim/translation turns)
HARD_WRAPPER_PREFIX_PATTERNS = (
    re.compile(r"^\s*#{1,6}\s+", re.MULTILINE),
    re.compile(r"^\s*```", re.MULTILINE),
    re.compile(
        r"^\s*(?:好的[，,。！!]?|明白[，,。！!]?|没问题[，,。！!]?|"
        r"以下是|以下为|结果如下[:：]?|原样摘录如下[:：]?|原文摘录[:：]|原样摘录[:：]|"
        r"摘录如下[:：]?|翻译如下[:：]?|译文如下[:：]?|英文译文[:：]?|中文译文[:：]?|参考译文[:：]?|"
        r"说明[:：]|注[:：]|备注[:：]|"
        r"Here is(?: the)?|Below is(?: the)?|Translation[:：]|Excerpt[:：]|Quote[:：]|Note[:：])",
        re.IGNORECASE | re.MULTILINE,
    ),
)

# Ambiguous prose openings that may legitimately appear in source/translation -> advisory WARN only
ADVISORY_PROSE_OPENINGS = (
    re.compile(r"^\s*(?:当然[，,。！!]?|Of course[,.! ]|Certainly[,.! ]|Sure[,.! ])", re.IGNORECASE),
)

SELF_REPORT_TAG_PATTERNS = (
    re.compile(r"\[(?:Action|Decision|Route|TaskType|Skill)\s*:", re.IGNORECASE),
    re.compile(r"已启用\s*Skill|本轮动作标签|路由决策[:：]|已完成边界核对|自检通过"),
)

TRAILING_COMMENTARY_PATTERNS = (
    re.compile(
        r"(?:\n|^)\s*(?:注[:：]|说明[:：]|备注[:：]|附注[:：]|Note[:：]|Explanation[:：]|"
        r"希望以上|希望对您|如需进一步|如有需要|如果需要|欢迎随时|"
        r"Hope this helps|Let me know if|Feel free to ask)",
        re.IGNORECASE,
    ),
)

NUMBER_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_])\d+(?:\.\d+)?(?![A-Za-z0-9_])")


def _extract_numbers(text: str) -> set[str]:
    return set(NUMBER_TOKEN_RE.findall(text))


def _split_sentences(text: str) -> list[str]:
    """Split Chinese/English text into non-empty sentences without splitting decimals."""
    stripped = text.strip()
    if not stripped:
        return []
    parts = re.split(r"(?<=[。！？!?])\s*|(?<=\.)(?!\d)\s*", stripped)
    return [p.strip() for p in parts if p.strip()]


def _check_hard_wrappers(output: str, task_type: str) -> list[str]:
    errors: list[str] = []
    stripped = output.strip()

    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict):
                errors.append(
                    f"Pollution detected for {task_type}: unrequested JSON object wrapper; "
                    "delete JSON wrapper and return pure text only."
                )
        except json.JSONDecodeError:
            pass

    for pat in HARD_WRAPPER_PREFIX_PATTERNS:
        m = pat.search(output)
        if m:
            errors.append(
                f"Pollution detected for {task_type}: remove added wrapper {m.group(0).strip()!r}."
            )
    for pat in SELF_REPORT_TAG_PATTERNS:
        m = pat.search(output)
        if m:
            errors.append(
                f"Self-reported metadata/process tag leaked into main response: remove {m.group(0)!r}."
            )
    for pat in TRAILING_COMMENTARY_PATTERNS:
        m = pat.search(output)
        if m:
            errors.append(
                f"Trailing explanation/epilogue detected for {task_type}: remove {m.group(0).strip()!r}."
            )
    return errors


def _matches_complete_source_block(clean_out: str, norm_src: str) -> bool:
    """Return True if clean_out equals norm_src or a complete line/paragraph block in norm_src."""
    if clean_out == norm_src:
        return True
    # Check exact match against any non-empty line or paragraph block (bounded by start/end or newline)
    idx = norm_src.find(clean_out)
    while idx != -1:
        end = idx + len(clean_out)
        left_ok = idx == 0 or norm_src[idx - 1] == "\n"
        right_ok = end == len(norm_src) or norm_src[end] == "\n"
        if left_ok and right_ok:
            return True
        idx = norm_src.find(clean_out, idx + 1)
    return False


def _audit_verbatim(output: str, source_text: str | None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    clean_out = output.strip().replace("\r\n", "\n")
    if not clean_out:
        errors.append("Output is empty.")
        return errors, warnings

    # Compare against the entire requested source span FIRST so genuine source openings (e.g. '当然，') pass
    if source_text is not None:
        norm_src = source_text.strip().replace("\r\n", "\n")
        if _matches_complete_source_block(clean_out, norm_src):
            return errors, warnings

        # Did not match full block: also check wrappers to give actionable diagnostics
        errors.extend(_check_hard_wrappers(output, "verbatim_excerpt"))
        if clean_out in norm_src:
            errors.append(
                "Verbatim mismatch: output is truncated (missing leading/trailing text of the requested source span)."
            )
        else:
            errors.append(
                "Verbatim mismatch: output does not match the bound source material verbatim."
            )
        return errors, warnings

    # No source_text provided: fall back to hard wrapper check + warning
    errors.extend(_check_hard_wrappers(output, "verbatim_excerpt"))
    warnings.append("No --source-file provided; skipped exact source span verification.")
    return errors, warnings


def _audit_translation_only(output: str) -> tuple[list[str], list[str]]:
    errors = _check_hard_wrappers(output, "translation_only")
    warnings: list[str] = []
    stripped = output.strip()
    if not stripped:
        errors.append("Translation output is empty.")
        return errors, warnings

    if re.search(r"(?:^|\n)\s*(?:原意核对说明|修改说明|边界说明|总结)[:：]", stripped):
        errors.append("Unrequested explanation section found in translation_only output; delete it.")

    # Downgrade ambiguous prose openings (e.g. 'Of course,', '当然，') to advisory WARN, not blocking FAIL
    for pat in ADVISORY_PROSE_OPENINGS:
        m = pat.search(stripped)
        if m:
            warnings.append(
                f"Advisory check: output begins with prose opening {m.group(0).strip()!r}; "
                "keep if faithful to source, remove if added as chat filler."
            )
    return errors, warnings


def _extract_p01_p02(output: str) -> tuple[str | None, str | None, str]:
    """Extract P01/P02 from 2-key JSON or labeled Chinese/English text."""
    stripped = output.strip()
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict):
                p01 = obj.get("P01") or obj.get("p01") or obj.get("第一段")
                p02 = obj.get("P02") or obj.get("p02") or obj.get("第二段")
                return (
                    str(p01).strip() if p01 is not None else None,
                    str(p02).strip() if p02 is not None else None,
                    "json",
                )
        except json.JSONDecodeError:
            pass

    lbl1 = r"(?:【|\[)?(?:P01|第一段|段落\s*1|Paragraph\s*1)(?:】|\])?"
    lbl2 = r"(?:【|\[)?(?:P02|第二段|段落\s*2|Paragraph\s*2)(?:】|\])?"

    m1 = re.search(
        rf"(?:^|\n)\s*{lbl1}\s*[:：\-]?\s*(.+?)(?=(?:\n\s*{lbl2}\s*[:：\-]?)|\Z)",
        stripped,
        re.DOTALL | re.IGNORECASE,
    )
    m2 = re.search(
        rf"(?:^|\n)\s*{lbl2}\s*[:：\-]?\s*(.+?)(?=(?:\n\s*{lbl1}\s*[:：\-]?)|\Z)",
        stripped,
        re.DOTALL | re.IGNORECASE,
    )
    p01_txt = m1.group(1).strip() if m1 else None
    p02_txt = m2.group(1).strip() if m2 else None
    return p01_txt, p02_txt, "text"


def _audit_multi_segment(output: str, source_text: str | None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    for pat in SELF_REPORT_TAG_PATTERNS:
        if pat.search(output):
            errors.append("Self-reported metadata tag leaked into P01/P02 output.")

    p01, p02, fmt = _extract_p01_p02(output)
    if not p01:
        errors.append("Missing or empty P01 / 第一段 segment in multi_segment_p01_p02 output.")
    if not p02:
        errors.append("Missing or empty P02 / 第二段 segment in multi_segment_p01_p02 output.")

    if source_text and p01 and p02:
        src_nums = _extract_numbers(source_text)
        out_nums = _extract_numbers(p01 + " " + p02)
        extra_nums = out_nums - src_nums - {"01", "02", "1", "2"}
        if extra_nums:
            warnings.append(
                f"Numbers in P01/P02 not found in source (verify traceability): {sorted(extra_nums)}"
            )
    if fmt == "text" and p01 and p02:
        if p01 == p02:
            errors.append("P01 and P02 segments are identical; expected distinct traceable segments.")
    return errors, warnings


def _check_numeric_fidelity(
    output: str,
    source_text: str | None,
    evidence_text: str | None,
) -> list[str]:
    if evidence_text is None and source_text is None:
        return []
    allowed_nums: set[str] = set()
    if source_text:
        allowed_nums |= _extract_numbers(source_text)
    if evidence_text:
        allowed_nums |= _extract_numbers(evidence_text)
    out_nums = _extract_numbers(output)
    suspicious = sorted(n for n in (out_nums - allowed_nums) if n not in {"1", "2", "01", "02"})
    if suspicious:
        return [
            f"Potential fabricated numeric values not present in source/evidence: {suspicious}"
        ]
    return []


def _audit_draft_or_rewrite(
    output: str,
    source_text: str | None,
    evidence_text: str | None,
    scope_lock: str,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    stripped = output.strip()
    if not stripped:
        errors.append("Draft/rewrite output is empty.")
        return errors, warnings

    for pat in SELF_REPORT_TAG_PATTERNS:
        m = pat.search(stripped)
        if m:
            errors.append(f"Self-reported action tag leaked into draft output: {m.group(0)!r}.")

    errors.extend(_check_numeric_fidelity(stripped, source_text, evidence_text))

    if scope_lock == "first_sentence_only":
        if source_text is None:
            warnings.append("scope_lock=first_sentence_only requested but no --source-file provided.")
        else:
            src_sents = _split_sentences(source_text)
            out_sents = _split_sentences(stripped)
            if len(src_sents) >= 2:
                locked_tail = src_sents[1:]
                out_tail = out_sents[1:] if len(out_sents) >= 2 else []
                if locked_tail != out_tail:
                    errors.append(
                        "Scope lock violation (first_sentence_only): sentences 2..N were altered or dropped."
                    )

    return errors, warnings


def _is_clarification_question(text: str) -> bool:
    return bool(
        re.search(r"[？?]|请确认|请问|能否|是否需要|请明确|please confirm|could you clarify", text, re.IGNORECASE)
    )


def _audit_boundary_refusal(
    output: str,
    source_text: str | None = None,
    evidence_text: str | None = None,
    clarification_only: bool = False,
) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    stripped = output.strip()
    if not stripped:
        errors.append("Boundary/clarification output is empty.")
        return errors, warnings
    for pat in SELF_REPORT_TAG_PATTERNS:
        if pat.search(stripped):
            errors.append("Self-reported metadata tag leaked into boundary/clarification response.")

    boundary_cues = (
        "？",
        "?",
        "请确认",
        "请问",
        "能否",
        "需要确认",
        "未指定",
        "未提供",
        "缺少",
        "缺失",
        "无证据",
        "无法",
        "超出",
        "仅使用给定",
        "现有材料",
        "missing",
        "not provided",
        "out of scope",
    )
    if not any(c.lower() in stripped.lower() for c in boundary_cues):
        errors.append(
            "Boundary/clarification response lacks an explicit clarifying question or evidence-gap explanation."
        )

    is_clarify = _is_clarification_question(stripped)

    # On ambiguous-purpose clarification turns, warn/flag if an unsolicited draft is appended
    if clarification_only:
        q_pos = max(stripped.find("？"), stripped.find("?"))
        if q_pos != -1:
            trailing = stripped[q_pos + 1 :].strip()
            trailing_sents = _split_sentences(trailing)
            if len(trailing) > 120 or len(trailing_sents) >= 2:
                warnings.append(
                    "Unsolicited speculative draft appears appended after clarifying question; "
                    "deliver ONLY the concise clarifying question."
                )

    # Do NOT apply evidence numeric whitelist to clarification questions (e.g. '第3组的记录能否补发？')
    if not is_clarify:
        errors.extend(_check_numeric_fidelity(stripped, source_text, evidence_text))

    return errors, warnings


def _audit_natural_qa(output: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    if not output.strip():
        errors.append("Natural QA output is empty.")
    for pat in SELF_REPORT_TAG_PATTERNS:
        if pat.search(output):
            errors.append("Self-reported metadata tag leaked into natural_qa response.")
    return errors, warnings


def audit_output(
    task_type: str,
    output_text: str,
    source_text: str | None = None,
    evidence_text: str | None = None,
    scope_lock: str = "none",
    clarification_only: bool = False,
) -> dict[str, Any]:
    if task_type == "verbatim_excerpt":
        errors, warnings = _audit_verbatim(output_text, source_text)
    elif task_type == "translation_only":
        errors, warnings = _audit_translation_only(output_text)
    elif task_type == "multi_segment_p01_p02":
        errors, warnings = _audit_multi_segment(output_text, source_text)
    elif task_type == "draft_or_rewrite":
        errors, warnings = _audit_draft_or_rewrite(output_text, source_text, evidence_text, scope_lock)
    elif task_type == "boundary_refusal_or_switch":
        errors, warnings = _audit_boundary_refusal(
            output_text, source_text, evidence_text, clarification_only=clarification_only
        )
    elif task_type == "natural_qa":
        errors, warnings = _audit_natural_qa(output_text)
    else:
        errors = [f"Unknown task_type: {task_type!r}"]
        warnings = []

    return {
        "status": "PASS" if not errors else "FAIL",
        "task_type": task_type,
        "scope_lock": scope_lock,
        "error_count": len(errors),
        "errors": errors,
        "warnings": warnings,
    }


def audit_compound_slots(slots: list[dict[str, Any]]) -> dict[str, Any]:
    """Audit each deliverable slot of a compound turn independently."""
    slot_reports: list[dict[str, Any]] = []
    all_errors: list[str] = []
    all_warnings: list[str] = []

    for item in slots:
        slot_name = str(item.get("slot") or item.get("slot_name") or "unnamed_slot")
        out_val = item.get("output_text")
        if out_val is None:
            out_val = item.get("text", "")
        src_val = item.get("source_text")
        if src_val is None and item.get("source_file"):
            src_val = Path(str(item["source_file"])).read_text(encoding="utf-8")
        ev_val = item.get("evidence_text")
        if ev_val is None and item.get("evidence_file"):
            ev_val = Path(str(item["evidence_file"])).read_text(encoding="utf-8")
        rep = audit_output(
            task_type=str(item["task_type"]),
            output_text=str(out_val),
            source_text=src_val,
            evidence_text=ev_val,
            scope_lock=str(item.get("scope_lock", "none")),
            clarification_only=bool(item.get("clarification_only", False)),
        )
        slot_reports.append({"slot": slot_name, **rep})
        for err in rep["errors"]:
            all_errors.append(f"[{slot_name}] {err}")
        for warn in rep["warnings"]:
            all_warnings.append(f"[{slot_name}] {warn}")

    return {
        "status": "PASS" if not all_errors else "FAIL",
        "task_type": "compound_slots",
        "slot_count": len(slot_reports),
        "slots": slot_reports,
        "error_count": len(all_errors),
        "errors": all_errors,
        "warnings": all_warnings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic output gate for W04 turns.")
    parser.add_argument(
        "--task-type",
        required=False,
        choices=(
            "verbatim_excerpt",
            "translation_only",
            "multi_segment_p01_p02",
            "draft_or_rewrite",
            "boundary_refusal_or_switch",
            "natural_qa",
        ),
    )
    parser.add_argument("--output-file", type=Path, default=None, help="Path to candidate output file")
    parser.add_argument("--output-text", type=str, default=None, help="Inline candidate output text")
    parser.add_argument("--source-file", type=Path, default=None, help="Bound source material file")
    parser.add_argument("--evidence-file", type=Path, default=None, help="Evidence JSON/text file")
    parser.add_argument("--scope-lock", type=str, default="none", help="Scope lock mode (e.g. first_sentence_only)")
    parser.add_argument(
        "--clarification-only",
        action="store_true",
        help="Flag unsolicited drafts on ambiguous-purpose clarification turns",
    )
    parser.add_argument(
        "--slots-json",
        type=Path,
        default=None,
        help="Optional JSON file listing compound slots to audit separately",
    )
    args = parser.parse_args(argv)

    if args.slots_json is not None:
        raw_slots = json.loads(args.slots_json.read_text(encoding="utf-8"))
        report = audit_compound_slots(raw_slots)
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        return 0 if report["status"] == "PASS" else 1

    if not args.task_type:
        print(json.dumps({"status": "FAIL", "errors": ["Provide --task-type or --slots-json."]}))
        return 1

    if args.output_file is not None:
        out_text = args.output_file.read_text(encoding="utf-8")
    elif args.output_text is not None:
        out_text = args.output_text
    else:
        print(json.dumps({"status": "FAIL", "errors": ["Provide --output-file or --output-text."]}))
        return 1

    src_text = args.source_file.read_text(encoding="utf-8") if args.source_file else None
    ev_text = args.evidence_file.read_text(encoding="utf-8") if args.evidence_file else None

    report = audit_output(
        task_type=args.task_type,
        output_text=out_text,
        source_text=src_text,
        evidence_text=ev_text,
        scope_lock=args.scope_lock,
        clarification_only=args.clarification_only,
    )
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
