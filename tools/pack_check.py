#!/usr/bin/env python3
"""Harbor package validator for W04 skill directory (pure Python stdlib)."""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ALLOWED_EXTENSIONS = {
    ".md",
    ".txt",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    ".csv",
    ".tex",
    ".py",
    ".sh",
    ".js",
    ".html",
    ".css",
    ".svg",
}
ALLOWED_BARE_NAMES = {"LICENSE"}
MAX_FILES = 50
MAX_FILE_BYTES = 500 * 1024
MAX_TOTAL_BYTES = 2 * 1024 * 1024
MAX_SKILL_MD_LINES = 200

SECRET_PATTERNS = (
    re.compile(r"sk-[A-Za-z0-9]{20,}"),
    re.compile(r"ghp_[A-Za-z0-9]{20,}"),
    re.compile(r"AIza[0-9A-Za-z\-_]{30,}"),
    re.compile(r"(?i)(?:api_key|secret_key|password)\s*[:=]\s*['\"][^'\"]{8,}['\"]"),
)

STDLIB_NAMES = set(getattr(sys, "stdlib_module_names", ()))


def check_frontmatter(skill_md: Path) -> list[str]:
    errors: list[str] = []
    text = skill_md.read_text(encoding="utf-8")
    lines = text.splitlines()
    if len(lines) >= MAX_SKILL_MD_LINES:
        errors.append(f"SKILL.md has {len(lines)} lines (must be < {MAX_SKILL_MD_LINES}).")
    if not lines or lines[0].strip() != "---":
        errors.append("SKILL.md missing opening YAML frontmatter '---'.")
        return errors
    try:
        end_idx = lines[1:].index("---") + 1
    except ValueError:
        errors.append("SKILL.md missing closing YAML frontmatter '---'.")
        return errors
    fm = "\n".join(lines[1:end_idx])
    if not re.search(r"^name:\s*\S+", fm, re.MULTILINE):
        errors.append("SKILL.md frontmatter missing 'name'.")
    if not re.search(r"^description:\s*\S+", fm, re.MULTILINE):
        errors.append("SKILL.md frontmatter missing 'description'.")
    return errors


def check_python_stdlib_only(py_file: Path) -> list[str]:
    errors: list[str] = []
    source = py_file.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(py_file))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root == "cv2" or (STDLIB_NAMES and root not in STDLIB_NAMES):
                    errors.append(f"{py_file.name}: forbidden non-stdlib import {root!r}.")
        elif isinstance(node, ast.ImportFrom):
            if node.level == 0 and node.module:
                root = node.module.split(".")[0]
                if root == "cv2" or (STDLIB_NAMES and root not in STDLIB_NAMES):
                    errors.append(f"{py_file.name}: forbidden non-stdlib import {root!r}.")
    return errors


def validate_skill_package(skill_dir: Path) -> tuple[bool, list[str], dict[str, int]]:
    errors: list[str] = []
    if not skill_dir.is_dir():
        return False, [f"Skill directory does not exist: {skill_dir}"], {}

    files: list[Path] = []
    total_bytes = 0

    for item in sorted(skill_dir.rglob("*")):
        if item.is_symlink():
            errors.append(f"Symlink forbidden: {item}")
            continue
        if item.is_dir():
            if item.name == "__pycache__":
                errors.append(f"Forbidden __pycache__ directory: {item}")
            continue

        files.append(item)
        rel = item.relative_to(skill_dir)
        if item.suffix == ".pyc" or "__pycache__" in rel.parts:
            errors.append(f"Forbidden bytecode artifact: {rel}")
            continue

        if item.suffix.lower() not in ALLOWED_EXTENSIONS and item.name not in ALLOWED_BARE_NAMES:
            errors.append(f"Disallowed file type: {rel}")

        size = item.stat().st_size
        total_bytes += size
        if size > MAX_FILE_BYTES:
            errors.append(f"File exceeds 500 KB: {rel} ({size} bytes)")

        # Verify UTF-8 text and no secret leaks
        try:
            content = item.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            errors.append(f"Non-UTF-8 or binary file detected: {rel}")
            continue

        for pat in SECRET_PATTERNS:
            if pat.search(content):
                errors.append(f"Potential secret detected in {rel}")

        if item.suffix == ".py":
            errors.extend(check_python_stdlib_only(item))

    if len(files) > MAX_FILES:
        errors.append(f"Too many files: {len(files)} > {MAX_FILES}")
    if total_bytes > MAX_TOTAL_BYTES:
        errors.append(f"Package exceeds 2 MB: {total_bytes} bytes")

    skill_md = skill_dir / "SKILL.md"
    if not skill_md.exists():
        errors.append("Missing required SKILL.md at package root.")
    else:
        errors.extend(check_frontmatter(skill_md))

    sub_md = skill_dir / "SUBMISSION.md"
    if not sub_md.exists():
        errors.append("Missing required SUBMISSION.md at package root.")
    else:
        sub_text = sub_md.read_text(encoding="utf-8")
        for heading in ("好任务", "好作品", "好效果"):
            if heading not in sub_text:
                errors.append(f"SUBMISSION.md missing required section: {heading}")

    gh_txt = skill_dir / "GITHUB_URL.txt"
    if not gh_txt.exists():
        errors.append("Missing required GITHUB_URL.txt at package root.")
    else:
        first_line = gh_txt.read_text(encoding="utf-8").splitlines()[0].strip() if gh_txt.read_text(encoding="utf-8").splitlines() else ""
        if not first_line.startswith("https://github.com/"):
            errors.append(f"GITHUB_URL.txt first line must be a GitHub URL, got: {first_line!r}")

    stats = {
        "file_count": len(files),
        "total_bytes": total_bytes,
    }
    return len(errors) == 0, errors, stats


def main() -> int:
    default_skill = Path(__file__).resolve().parent.parent / "skill"
    skill_dir = Path(sys.argv[1]) if len(sys.argv) > 1 else default_skill
    ok, errors, stats = validate_skill_package(skill_dir)
    if ok:
        print(
            f"PACK_CHECK PASS: {skill_dir} "
            f"(files={stats['file_count']}, bytes={stats['total_bytes']})"
        )
        return 0
    print(f"PACK_CHECK FAIL: {skill_dir}", file=sys.stderr)
    for err in errors:
        print(f"  - {err}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
