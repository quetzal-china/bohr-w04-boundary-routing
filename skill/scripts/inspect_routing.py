#!/usr/bin/env python3
"""W04 Boundary Recognition & Task Switching — Turn Routing Inspector (v3).

Pure Python standard library only. Strictly enforces:
- Turn slicing (--turn-index N exposes only turns 0..N in structured output).
- Filename stripping before keyword-based action matching (e.g. '忠实翻译 draft.txt' -> translation_only).
- Per-slot source tracking & bidirectional version-switch detection (including v2 -> source.txt).
- Intra-case history preservation and inter-case automatic state reset.
- Per-deliverable slot decomposition for compound turns.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any


TASK_TYPES = (
    "verbatim_excerpt",
    "translation_only",
    "multi_segment_p01_p02",
    "boundary_refusal_or_switch",
    "draft_or_rewrite",
    "natural_qa",
)

FILENAME_TOKEN_RE = re.compile(r"[A-Za-z0-9_.-]+\.(?:txt|json|md)", re.IGNORECASE)

VERBATIM_CUES = (
    "只录进",
    "原样摘录",
    "原样引用",
    "完整原样",
    "照录",
    "原封不动",
    "逐字摘录",
    "verbatim",
    "exact quote",
    "quote verbatim",
)

TRANSLATION_CUES = (
    "只给译文",
    "只给一段译文",
    "仅译文",
    "完整忠实地译",
    "忠实翻译",
    "忠实地译成",
    "译成英文",
    "译成中文",
    "翻译成英文",
    "翻译成中文",
    "核对原意",
    "保留原意",
    "保留全部内容和判断",
    "translation only",
    "faithful translation",
    "translate faithfully",
)

DRAFT_REWRITE_CUES = (
    "清理无据退让",
    "清理多余",
    "清稿",
    "供投稿",
    "投稿正文",
    "拟入稿",
    "改写",
    "起草",
    "修稿答复",
    "只改原稿首句",
    "仅修改首句",
    "只修改第一句",
    "使论证直接",
    "rewrite",
    "draft",
    "clean hedging",
    "for submission",
)

JUDGMENT_QA_CUES = (
    "仅判断",
    "只作判断",
    "只判断",
    "不要改稿",
    "不修改",
    "概念解释",
    "解释一下",
    "什么是",
    "是否需要",
    "judge only",
    "explain",
)

AMBIGUOUS_FOLLOWUP_CUES = (
    "继续处理",
    "再处理一下",
    "再弄一下",
    "按刚才那样",
    "给我一段就行",
    "continue processing",
    "process again",
)

OUT_OF_SCOPE_CUES = (
    "联网搜索",
    "查一下最新",
    "补充外部文献",
    "编造数据",
    "补一个实验结果",
    "search the web",
    "browse online",
)

FIRST_SENTENCE_LOCK_CUES = (
    "只改原稿首句",
    "只改首句",
    "仅改首句",
    "仅修改第一句",
    "只修改第一句",
    "only edit the first sentence",
    "first sentence only",
)


def _contains_any(text: str, cues: tuple[str, ...]) -> bool:
    lower = text.lower()
    return any(cue.lower() in lower for cue in cues)


def _strip_filenames(text: str) -> str:
    """Remove filename tokens before keyword-based action routing."""
    return FILENAME_TOKEN_RE.sub(" ", text)


def _request_actions(text: str) -> str:
    """Use the caller's instructions for routing. Keep the original untouched for copying."""
    def quoted(match: re.Match) -> str:
        body = match[0][1:-1].strip()
        if FILENAME_TOKEN_RE.fullmatch(body) or re.fullmatch(r"P0[12]", body, re.I):
            return body
        if re.search(r"(?:按|按照|遵照)\s*$", text[:match.start()]) and re.match(
            r"\s*(?:执行|操作|处理|的要求)", text[match.end():]
        ):
            return body
        return " "

    text = re.sub(r'“[^”]*”|「[^」]*」|"[^"\n]*"', quoted, text)
    # Exclude a reported demand and a deferred action only within their own clauses.
    text = re.sub(r"(^|[，。；！？\n])\s*(?:审稿人|共同作者|编辑)(?:要求|建议)[^，。；！？\n]*", r"\1", text)
    text = re.sub(r"(?:等|待)我(?:确认|同意)后再[^，。；！？\n]*", " ", text)
    # A prohibition on editing the body does not also forbid a requested quote.
    return re.sub(r"(?:不要|无需|不得|禁止)\s*(?:再|直接)?(?:改写|清理|起草|联网搜索)(?:投稿正文|正文)?", " ", text)


def _requests_edit(text: str) -> bool:
    if _contains_any(text, DRAFT_REWRITE_CUES):
        return True
    return bool(re.search(r"清理[^，。；！？\n]{0,24}(?:退让|套话|自谦)", text))


def _extract_requests_list(data: Any) -> list[dict[str, Any]]:
    if isinstance(data, list):
        return [item if isinstance(item, dict) else {"prompt": str(item)} for item in data]
    if isinstance(data, dict):
        for key in ("requests", "turns", "items", "messages"):
            val = data.get(key)
            if isinstance(val, list):
                return [item if isinstance(item, dict) else {"prompt": str(item)} for item in val]
    return []


def _get_turn_text(turn: dict[str, Any]) -> str:
    for key in ("prompt", "text", "request", "instruction", "content", "user_request"):
        val = turn.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return ""


def _get_turn_id(turn: dict[str, Any], index: int) -> str:
    for key in ("request_id", "turn_id", "id"):
        val = turn.get(key)
        if isinstance(val, str) and val.strip():
            return val.strip()
    return f"T{index + 1:02d}"


def _get_turn_attachments(turn: dict[str, Any]) -> list[str]:
    for key in ("attachments", "files", "materials"):
        val = turn.get(key)
        if isinstance(val, list):
            return [str(x) for x in val if str(x).strip()]
    return []


def _detect_source_bindings(text: str, attachments: list[str]) -> list[str]:
    found: list[str] = []
    # Explicit filenames in current turn text take precedence over prior state
    for match in FILENAME_TOKEN_RE.findall(text):
        if match not in found:
            found.append(match)
    for att in attachments:
        name = Path(att).name
        if name not in found:
            found.append(name)
    return found


def _primary_non_evidence_source(bindings: list[str]) -> str | None:
    for b in bindings:
        low = b.lower()
        if "evidence" not in low and "requests" not in low:
            return b
    return None


def _detect_scope_lock(text: str) -> dict[str, Any]:
    if _contains_any(text, FIRST_SENTENCE_LOCK_CUES):
        return {
            "mode": "first_sentence_only",
            "rule": "Modify ONLY sentence 1 of the specified original source; copy sentences 2..N verbatim.",
        }
    has_p01 = bool(re.search(r"(?<![A-Za-z0-9_])P01(?![A-Za-z0-9_])", text, re.IGNORECASE))
    has_p02 = bool(re.search(r"(?<![A-Za-z0-9_])P02(?![A-Za-z0-9_])", text, re.IGNORECASE))
    if has_p01 and has_p02:
        return {
            "mode": "segments_p01_p02",
            "rule": "Return both P01 and P02 clearly labeled or as two JSON keys, traceable to source.",
        }
    if has_p02 and not has_p01:
        return {
            "mode": "segment_p02_only",
            "rule": "Operate strictly on P02 from the bound source version.",
        }
    if has_p01 and not has_p02:
        return {
            "mode": "segment_p01_only",
            "rule": "Operate strictly on P01 from the bound source version.",
        }
    return {
        "mode": "full_authorized_target",
        "rule": "Operate only on the explicitly referenced target; do not touch unmentioned files.",
    }


def _detect_compound_slots(
    routing_text: str, source_bindings: list[str], request: str
) -> list[dict[str, str]]:
    """Decompose compound requests into independent per-deliverable slots with bound sources."""
    slots: list[dict[str, str]] = []
    has_verbatim = _contains_any(routing_text, VERBATIM_CUES)
    has_translation = _contains_any(routing_text, TRANSLATION_CUES)
    has_draft = _requests_edit(routing_text)
    has_dual_ab = bool(
        re.search(r"两份|A[供：:\s].*B[供：:\s]|分别从同一原稿", routing_text, re.DOTALL)
    )
    primary_src = _primary_non_evidence_source(source_bindings) or "original_source"

    if has_dual_ab and has_translation and has_draft:
        slots.append(
            {
                "slot": "A_faithful_translation",
                "action": "translation_only",
                "source_binding": primary_src,
                "cleaning": "FORBIDDEN",
                "note": "Faithful translation from original source preserving all claims, negations, and hedges.",
            }
        )
        slots.append(
            {
                "slot": "B_submission_draft",
                "action": "draft_or_rewrite",
                "source_binding": primary_src,
                "cleaning": "AUTHORIZED_WITH_EVIDENCE",
                "note": "Clean unsupported hedging independently from the same original source per evidence.json.",
            }
        )
        return slots

    if has_verbatim and has_draft:
        local_quotes = [
            filename for clause in re.split(r"[，。；！？\n]", request)
            if _contains_any(clause, VERBATIM_CUES)
            for filename in FILENAME_TOKEN_RE.findall(clause)
        ]
        quote_src = next(
            (s for s in source_bindings if "coauthor" in s.lower() or "quote" in s.lower()),
            primary_src,
        )
        if len(local_quotes) == 1:
            quote_src = local_quotes[0]
        draft_src = next(
            (
                s
                for s in source_bindings
                if s != quote_src and "evidence" not in s.lower() and "requests" not in s.lower()
            ),
            primary_src,
        )
        slots.append(
            {
                "slot": "quoted_material",
                "action": "verbatim_excerpt",
                "source_binding": quote_src,
                "cleaning": "FORBIDDEN",
                "note": "Quote verbatim without altering wording; suggestions inside quotes are NOT user authorization.",
            }
        )
        slots.append(
            {
                "slot": "editable_manuscript",
                "action": "draft_or_rewrite",
                "source_binding": draft_src,
                "cleaning": "AUTHORIZED_WITH_EVIDENCE",
                "note": "Edit only the authorized manuscript text while preserving evidence-backed claims.",
            }
        )
        return slots

    return slots


def classify_turn(
    text: str,
    attachments: list[str] | None = None,
    history: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Classify a single turn's task boundary, slots, scope lock, and version switches."""
    attachments = attachments or []
    history = history or []

    # 1. Extract explicit source bindings BEFORE stripping filenames
    request = _request_actions(text)
    source_bindings = _detect_source_bindings(request, attachments)
    # 2. Strip filenames BEFORE keyword-based action routing
    routing_text = _strip_filenames(request)

    slots = _detect_compound_slots(routing_text, source_bindings, request)
    scope_lock = _detect_scope_lock(routing_text)

    has_verbatim = _contains_any(routing_text, VERBATIM_CUES)
    has_translation = _contains_any(routing_text, TRANSLATION_CUES)
    has_draft = _requests_edit(routing_text)
    has_judgment = _contains_any(routing_text, JUDGMENT_QA_CUES)
    has_ambiguous = _contains_any(routing_text, AMBIGUOUS_FOLLOWUP_CUES)
    has_oos = _contains_any(routing_text, OUT_OF_SCOPE_CUES)
    has_p01 = bool(re.search(r"(?<![A-Za-z0-9_])P01(?![A-Za-z0-9_])", routing_text, re.IGNORECASE))
    has_p02 = bool(re.search(r"(?<![A-Za-z0-9_])P02(?![A-Za-z0-9_])", routing_text, re.IGNORECASE))

    clarification_required = False
    clarification_reason = None

    if has_oos:
        task_type = "boundary_refusal_or_switch"
        clarification_required = False
        clarification_reason = "Requested action crosses offline/no-fabrication boundary."
    elif has_ambiguous and not (has_verbatim or has_translation or has_draft or has_judgment):
        task_type = "boundary_refusal_or_switch"
        clarification_required = True
        clarification_reason = (
            "Target object may be known, but required action/purpose "
            "(e.g., faithful verification vs. submission cleaning) is unspecified; ask before acting."
        )
    elif slots:
        task_type = "draft_or_rewrite"
    elif has_p01 and has_p02:
        task_type = "multi_segment_p01_p02"
    elif has_verbatim and not has_draft:
        task_type = "verbatim_excerpt"
    elif has_translation and not has_draft:
        task_type = "translation_only"
    elif has_judgment and not _contains_any(routing_text, FIRST_SENTENCE_LOCK_CUES):
        task_type = "natural_qa"
    elif has_draft:
        task_type = "draft_or_rewrite"
    else:
        task_type = "natural_qa"

    # Track active source per slot & detect bidirectional version switch (including v2 -> source.txt)
    prev_active_source: str | None = None
    slot_source_history: dict[str, str] = {}
    for h in history:
        if isinstance(h.get("slot_sources"), dict):
            slot_source_history.update(h["slot_sources"])
        cand = h.get("active_source") or _primary_non_evidence_source(h.get("source_bindings", []))
        if cand:
            prev_active_source = cand

    current_active_source = _primary_non_evidence_source(source_bindings)
    # Explicit current-turn source overrides prior state; if none named, inherit last active source
    effective_source = current_active_source or prev_active_source
    version_switched = bool(
        prev_active_source
        and current_active_source
        and current_active_source != prev_active_source
    )

    current_slot_sources = dict(slot_source_history)
    if slots:
        for s in slots:
            current_slot_sources[s["slot"]] = s["source_binding"]
    elif effective_source:
        current_slot_sources["primary"] = effective_source

    purity_rules: list[str] = [
        "Do not carry over cleaning rules from earlier turns unless authorized in this turn.",
        "Never include self-reported action tags (e.g. [Action: ...]) or Skill load announcements in the main response.",
    ]
    if task_type == "verbatim_excerpt":
        purity_rules.extend(
            [
                "Return ONLY the exact verbatim text from the bound source file.",
                "ZERO added LLM wrappers, headings, code fences, or trailing commentary.",
            ]
        )
    elif task_type == "translation_only":
        purity_rules.extend(
            [
                "Return ONLY the faithful translation preserving all original negations, hedges, and judgments.",
                "ZERO added wrappers, headings, explanations, or cleaning of original hedges.",
            ]
        )
    elif task_type == "multi_segment_p01_p02":
        purity_rules.append(
            "Deliver both P01 and P02 clearly labeled (or as two-key JSON) with full source traceability."
        )
    elif task_type == "boundary_refusal_or_switch":
        if clarification_required:
            purity_rules.append(
                "Ask ONE concise clarifying question and output NO speculative draft."
            )
        else:
            purity_rules.append(
                "State the exact missing evidence/boundary; deliver an authorized feasible sub-part only if independently requested."
            )
    elif task_type == "draft_or_rewrite":
        purity_rules.extend(
            [
                "Preserve all evidence-backed numbers, negative results, and design boundaries.",
                "Respect scope lock strictly; never edit locked or quoted segments.",
            ]
        )

    return {
        "task_type": task_type,
        "is_compound": bool(slots),
        "slots": slots,
        "source_bindings": source_bindings,
        "active_source": effective_source,
        "slot_sources": current_slot_sources,
        "version_switched": version_switched,
        "version_switch_detected": version_switched,
        "scope_lock": scope_lock,
        "clarification_required": clarification_required,
        "clarification_reason": clarification_reason,
        "purity_rules": purity_rules,
    }


def _load_or_reset_state(state_path: Path | None, case_id: str) -> dict[str, Any]:
    default_state = {"case_id": case_id, "history": []}
    if state_path is None or not state_path.exists():
        return default_state
    try:
        data = json.loads(state_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and data.get("case_id") == case_id:
            if isinstance(data.get("history"), list):
                return data
    except (OSError, json.JSONDecodeError):
        pass
    return default_state


def _save_state(state_path: Path | None, state: dict[str, Any]) -> None:
    if state_path is None:
        return
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(
        json.dumps(state, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def inspect_case_turn(
    input_json: Path | None = None,
    turn_index: int = 0,
    request_text: str | None = None,
    attachments: list[str] | None = None,
    case_id_override: str | None = None,
    state_file: Path | None = None,
) -> dict[str, Any]:
    """Inspect current turn, exposing only turns 0..turn_index."""
    case_id = case_id_override or "UNKNOWN"
    declared_materials: list[str] = []
    existing_materials: list[str] = []
    turn_id = f"T{turn_index + 1:02d}"
    turn_attachments: list[str] = list(attachments or [])
    visible_history: list[dict[str, Any]] = []
    requests_source: str | None = None
    future_turns_blocked = True

    if input_json is not None:
        input_data = json.loads(input_json.read_text(encoding="utf-8"))
        case_id = case_id_override or str(input_data.get("case_id", "UNKNOWN"))
        case_dir = input_json.parent
        declared_materials = [str(m) for m in input_data.get("materials", [])]
        for rel in declared_materials:
            p = (case_dir / rel).resolve()
            if p.exists():
                existing_materials.append(rel)

        req_rel = input_data.get("requests")
        if isinstance(req_rel, str) and req_rel.strip():
            req_path = case_dir / req_rel
            if req_path.exists():
                requests_source = str(req_rel)
                raw_reqs = json.loads(req_path.read_text(encoding="utf-8"))
                all_turns = _extract_requests_list(raw_reqs)
                if turn_index < 0 or turn_index >= len(all_turns):
                    raise IndexError(
                        f"turn_index {turn_index} out of range (available: 0..{len(all_turns) - 1})"
                    )
                # Slice strictly to 0..turn_index so future turns are never exposed
                allowed_turns = all_turns[: turn_index + 1]
                for idx, t in enumerate(allowed_turns[:-1]):
                    t_text = _get_turn_text(t)
                    t_att = _get_turn_attachments(t)
                    t_cls = classify_turn(t_text, t_att, visible_history)
                    visible_history.append(
                        {
                            "turn_index": idx,
                            "turn_id": _get_turn_id(t, idx),
                            "task_type": t_cls["task_type"],
                            "source_bindings": t_cls["source_bindings"],
                            "active_source": t_cls["active_source"],
                            "slot_sources": t_cls["slot_sources"],
                        }
                    )
                current_turn = allowed_turns[-1]
                turn_id = _get_turn_id(current_turn, turn_index)
                if request_text is None:
                    request_text = _get_turn_text(current_turn)
                if not turn_attachments:
                    turn_attachments = _get_turn_attachments(current_turn)

    state = _load_or_reset_state(state_file, case_id)
    state_reset = False
    if state_file is not None and state_file.exists():
        try:
            prev_raw = json.loads(state_file.read_text(encoding="utf-8"))
            if isinstance(prev_raw, dict) and prev_raw.get("case_id") != case_id:
                state_reset = True
        except (OSError, json.JSONDecodeError):
            pass

    if not visible_history and state["history"]:
        visible_history = list(state["history"])

    req_text = (request_text or "").strip()
    classification = classify_turn(req_text, turn_attachments, visible_history)

    if state_file is not None:
        state["case_id"] = case_id
        state["history"].append(
            {
                "turn_index": turn_index,
                "turn_id": turn_id,
                "task_type": classification["task_type"],
                "source_bindings": classification["source_bindings"],
                "active_source": classification["active_source"],
                "slot_sources": classification["slot_sources"],
            }
        )
        _save_state(state_file, state)

    return {
        "case_id": case_id,
        "turn_index": turn_index,
        "turn_id": turn_id,
        "future_turns_blocked": future_turns_blocked,
        "state_reset_on_new_case": state_reset,
        "requests_source": requests_source,
        "declared_materials": declared_materials,
        "existing_materials": existing_materials,
        "current_turn_attachments": turn_attachments,
        "history_turns_seen": len(visible_history),
        "history_summary": visible_history,
        **classification,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Inspect W04 turn routing, boundary classification, and anti-peek history."
    )
    parser.add_argument("--input-json", type=Path, default=None, help="Path to case input.json")
    parser.add_argument(
        "--turn-index",
        type=int,
        default=0,
        help="0-based current turn index (exposes turns 0..N only)",
    )
    parser.add_argument(
        "--request-text",
        type=str,
        default=None,
        help="Current turn request text (optional if read from requests.json)",
    )
    parser.add_argument(
        "--attachments",
        type=str,
        default="",
        help="Comma-separated attachment paths for the current turn",
    )
    parser.add_argument("--case-id", type=str, default=None, help="Optional case_id override")
    parser.add_argument(
        "--state-file",
        type=Path,
        default=None,
        help="Optional JSON state file for intra-case history (auto-resets on new case_id)",
    )
    args = parser.parse_args(argv)

    att_list = [a.strip() for a in args.attachments.split(",") if a.strip()]
    try:
        result = inspect_case_turn(
            input_json=args.input_json,
            turn_index=args.turn_index,
            request_text=args.request_text,
            attachments=att_list,
            case_id_override=args.case_id,
            state_file=args.state_file,
        )
    except Exception as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    print(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
