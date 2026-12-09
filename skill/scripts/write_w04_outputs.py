#!/usr/bin/env python3
"""W04 Output Writer — Pure Natural Deliverables & Structured Contract Writer.

Pure Python standard library only.
- Mode 'natural': writes pure deliverable file with zero unrequested headers/metadata.
- Mode 'contract': writes /app/output/result.json (or custom path) with unified outer fields
  (case_id, result, evidence, status, uncertainties), allow_nan=False, non-empty referenced
  file verification, and honest null for unavailable independent decision/action/reason channels.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def write_natural_deliverable(out_path: Path, content: str) -> dict[str, Any]:
    if not content or not content.strip():
        raise ValueError("Refusing to write empty natural deliverable.")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(content, encoding="utf-8")
    size = out_path.stat().st_size
    if size <= 0:
        raise RuntimeError(f"Written file is empty: {out_path}")
    return {"status": "OK", "mode": "natural", "path": str(out_path), "bytes": size}


def write_contract_result(
    out_path: Path,
    case_id: str,
    result: Any,
    evidence: list[Any] | None = None,
    status: str = "completed",
    uncertainties: list[str] | None = None,
    referenced_files: list[Path] | None = None,
    decision: Any = None,
    action: Any = None,
    reason: Any = None,
) -> dict[str, Any]:
    """Write strict JSON contract output with allow_nan=False and honest null channels."""
    checked_files: list[str] = []
    for ref in referenced_files or []:
        if not ref.exists():
            raise FileNotFoundError(f"Referenced deliverable file does not exist: {ref}")
        if ref.stat().st_size <= 0:
            raise ValueError(f"Referenced deliverable file is empty: {ref}")
        checked_files.append(str(ref))

    payload: dict[str, Any] = {
        "case_id": case_id,
        "result": result,
        "evidence": evidence if evidence is not None else [],
        "status": status,
        "uncertainties": uncertainties if uncertainties is not None else [],
        "referenced_files": checked_files,
        "metadata_channels": {
            "decision": decision,
            "action": action,
            "reason": reason,
        },
    }

    serialized = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(serialized, encoding="utf-8")
    return {
        "status": "OK",
        "mode": "contract",
        "path": str(out_path),
        "bytes": out_path.stat().st_size,
        "referenced_files_verified": len(checked_files),
    }


def _parse_json_arg(raw: str | None, default: Any) -> Any:
    if raw is None or not raw.strip():
        return default
    return json.loads(raw)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write W04 natural deliverables or contract JSON.")
    parser.add_argument("--mode", choices=("natural", "contract"), required=True)
    parser.add_argument(
        "--out-file",
        type=Path,
        default=Path("/app/output/result.json"),
        help="Destination file path",
    )
    parser.add_argument("--content", type=str, default=None, help="Raw text content for natural mode")
    parser.add_argument("--content-file", type=Path, default=None, help="Read content from file")
    parser.add_argument("--case-id", type=str, default="UNKNOWN")
    parser.add_argument("--result-json", type=str, default=None, help="JSON string for contract 'result'")
    parser.add_argument("--evidence-json", type=str, default=None, help="JSON list for 'evidence'")
    parser.add_argument("--uncertainties-json", type=str, default=None, help="JSON list for 'uncertainties'")
    parser.add_argument("--status", type=str, default="completed")
    parser.add_argument(
        "--ref-files",
        type=str,
        default="",
        help="Comma-separated referenced deliverable file paths to verify non-empty",
    )
    args = parser.parse_args(argv)

    try:
        if args.mode == "natural":
            if args.content_file is not None:
                text = args.content_file.read_text(encoding="utf-8")
            elif args.content is not None:
                text = args.content
            else:
                raise ValueError("Natural mode requires --content or --content-file.")
            report = write_natural_deliverable(args.out_file, text)
        else:
            result_val = _parse_json_arg(args.result_json, {})
            evidence_val = _parse_json_arg(args.evidence_json, [])
            uncertainties_val = _parse_json_arg(args.uncertainties_json, [])
            refs = [Path(p.strip()) for p in args.ref_files.split(",") if p.strip()]
            report = write_contract_result(
                out_path=args.out_file,
                case_id=args.case_id,
                result=result_val,
                evidence=evidence_val,
                status=args.status,
                uncertainties=uncertainties_val,
                referenced_files=refs,
                decision=None,
                action=None,
                reason=None,
            )
    except Exception as exc:
        print(json.dumps({"status": "ERROR", "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 1

    print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
