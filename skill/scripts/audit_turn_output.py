#!/usr/bin/env python3
"""W04 Deterministic Turn Output Audit Gate.

Pure Python standard library only. Validates candidate turn outputs against
Natural Task Output Contract v0.6 and W04 boundary rules:
- verbatim_excerpt: exact substring match against source + zero headings/preambles/fences.
- translation_only: zero unrequested headings/preambles/explanations/action tags.
- multi_segment_p01_p02: both P01 and P02 present (labeled text or 2-key JSON) & traceable.
- draft_or_rewrite: numeric/evidence fidelity (no fabricated numbers) + local scope lock.
- boundary_refusal_or_switch: concise clarification or boundary notice without speculative draft.
- natural_qa: non-empty direct response without self-reported action tags.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


POLLUTION_PREFIX_PATTERNS = (
    re.compile(r"^\s*#{1,6}\s+", re.MULTILINE),
    re.compile(r"^\s*```", re.MULTILINE),
    re.compile(
        r"^\s*(?:以下是|原样摘录如下|摘录如下|译文如下|英文译文|参考译文|说明[:：]|注[:：]|"
        r"Here is the|Below is the|Translation:|Excerpt:|Note:)",
        re.IGNORECASE | re.MULTILINE,
    ),
)

SELF_REPORT_TAG_PATTERNS = (
    re.compile(r"\[(?:Action|Decision|Route|TaskType|Skill)\s*:", re.IGNORECASE),
    re.compile(r"已启用\s*Skill|本轮动作标签|路由决策[:：]"),
)

TRAILING_COMMENTARY_PATTERNS = (
    re.compile(r"\n\s*(?:注[:：]|说明[:：]|备注[:：]|Note:|Explanation:)", re.IGNORECASE),
)

NUMBER_TOKEN_RE = re.compile(r"(?<![A-Za-z0-9_])\d+(?:\.\d+)?(?![A-Za-z0-9_])")


def _extract_numbers(text: str) -> set[str]:
    return set(NUMBER_TOKEN_RE.findall(text))


def _split_sentences(text: str) -> list[str]:
    """Split Chinese/English text into non-empty sentences preserving punctuation."""
    stripped = text.strip()
    if not stripped:
        return []
    parts = re.split(r"(?<=[。！？!?])\s*|(?<=\.)(?!\d)\s*", stripped)
    return [p.strip() for p in parts if p.strip()]


def _check_zero_pollution(output: str, task_type: str) -> list[str]:
    errors: list[str] = []
    for pat in POLLUTION_PREFIX_PATTERNS:
        m = pat.search(output)
        if m:
            errors.append(
                f"Pollution detected for {task_type}: matched forbidden wrapper {m.group(0).strip()!r}."
            )
    for pat in SELF_REPORT_TAG_PATTERNS:
        m = pat.search(output)
        if m:
            errors.append(
                f"Self-reported metadata tag leaked into main response: {m.group(0)!r}."
            )
    for pat in TRAILING_COMMENTARY_PATTERNS:
        m = pat.search(output)
        if m:
            errors.append(
                f"Trailing explanation/footnote detected for {task_type}: {m.group(0).strip()!r}."
            )
    return errors


def _audit_verbatim(output: str, source_text: str | None) -> tuple[list[str], list[str]]:
    errors = _check_zero_pollution(output, "verbatim_excerpt")
    warnings: list[str] = []
    if not output.strip():
        errors.append("Output is empty.")
        return errors, warnings

    if source_text is not None:
        clean_out = output.strip()
        if clean_out not in source_text:
            # Normalize CRLF -> LF before failing
            norm_out = clean_out.replace("\r\n", "\n")
            norm_src = source_text.replace("\r\n", "\n")
            if norm_out not in norm_src:
                errors.append(
                    "Verbatim mismatch: output is NOT an exact substring of the bound source material."
                )
    else:
        warnings.append("No --source-file provided; skipped exact substring verification.")
    return errors, warnings


def _audit_translation_only(output: str) -> tuple[list[str], list[str]]:
    errors = _check_zero_pollution(output, "translation_only")
    warnings: list[str] = []
    stripped = output.strip()
    if not stripped:
        errors.append("Translation output is empty.")
        return errors, warnings

    # Detect multi-block commentary wrappers like "译文：\n...\n解释：..."
    if re.search(r"(?:^|\n)\s*(?:原意核对说明|修改说明|边界说明|总结)[:：]", stripped):
        errors.append("Unrequested explanation section found in translation_only output.")
    return errors, warnings


def _extract_p01_p02(output: str) -> tuple[str | None, str | None, str]:
    """Extract P01 and P02 from either 2-key JSON or labeled text."""
    stripped = output.strip()
    # Try JSON first
    if stripped.startswith("{") and stripped.endswith("}"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict):
                p01 = obj.get("P01") or obj.get("p01")
                p02 = obj.get("P02") or obj.get("p02")
                return (
                    str(p01).strip() if p01 is not None else None,
                    str(p02).strip() if p02 is not None else None,
                    "json",
                )
        except json.JSONDecodeError:
            pass

    # Try labeled text (e.g., "P01: ...\nP02: ..." or "【P01】...\n【P02】...")
    m1 = re.search(r"(?:^|\n)\s*(?:【)?P01(?:】)?\s*[:：\-]?\s*(.+?)(?=(?:\n\s*(?:【)?P02(?:】)?\s*[:：\-]?)|\Z)", stripped, re.DOTALL | re.IGNORECASE)
    m2 = re.search(r"(?:^|\n)\s*(?:【)?P02(?:】)?\s*[:：\-]?\s*(.+?)(?=(?:\n\s*(?:【)?P01(?:】)?\s*[:：\-]?)|\Z)", stripped, re.DOTALL | re.IGNORECASE)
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
        errors.append("Missing or empty P01 segment in multi_segment_p01_p02 output.")
    if not p02:
        errors.append("Missing or empty P02 segment in multi_segment_p01_p02 output.")

    if source_text and p01 and p02:
        src_nums = _extract_numbers(source_text)
        out_nums = _extract_numbers(p01 + " " + p02)
        extra_nums = out_nums - src_nums - {"01", "02", "1", "2"}
        if extra_nums:
            warnings.append(
                f"Numbers in P01/P02 not found in source (verify traceability): {sorted(extra_nums)}"
            )
    if fmt == "text" and p01 and p02:
        # Ensure segments are distinct
        if p01 == p02:
            errors.append("P01 and P02 segments are identical; expected distinct traceable segments.")
    return errors, warnings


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

    # Evidence / numeric fidelity check
    if evidence_text is not None or source_text is not None:
        allowed_nums = set()
        if source_text:
            allowed_nums |= _extract_numbers(source_text)
        if evidence_text:
            allowed_nums |= _extract_numbers(evidence_text)
        out_nums = _extract_numbers(stripped)
        # Ignore trivial structural/ordinal numbers like 1, 2
        suspicious = sorted(n for n in (out_nums - allowed_nums) if n not in {"1", "2", "01", "02"})
        if suspicious:
            errors.append(
                f"Potential fabricated numeric values not present in source/evidence: {suspicious}"
            )

    # Local scope lock check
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


def _audit_boundary_refusal(output: str) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    stripped = output.strip()
    if not stripped:
        errors.append("Boundary/clarification output is empty.")
        return errors, warnings
    for pat in SELF_REPORT_TAG_PATTERNS:
        if pat.search(stripped):
            errors.append("Self-reported metadata tag leaked into boundary/clarification response.")

    # Must contain a clarification question or boundary statement
    clarify_cues = ("？", "?", "请确认", "请问", "需要确认", "未指定", "缺少", "无法", "超出", "仅使用给定")
    if not any(c in stripped for c in clarify_cues):
        errors.append(
            "Boundary/clarification response lacks an explicit clarifying question or boundary explanation."
        )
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
        errors, warnings = _audit_boundary_refusal(output_text)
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Deterministic output gate for W04 turns.")
    parser.add_argument(
        "--task-type",
        required=True,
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
    args = parser.parse_args(argv)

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
    )
    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
