import json
from pathlib import Path

from clutched.clipboard import copy_text, read_text
from clutched.config import PROMPTS_DIR, get_course_paths
from clutched.schema import CoursePack, CourseSkeleton, LessonPayload
from clutched.validate import print_report, strip_json_text, validate_data


def format_issue_list(items: list[str], empty_label: str) -> str:
    if not items:
        return f"- {empty_label}"
    return "\n".join(f"- {item}" for item in items)


def build_repair_prompt(
    expected_kind: str,
    expected_lesson_id: str | None,
    errors: list[str],
    warnings: list[str],
    raw_output: str,
) -> str | None:
    template_path = PROMPTS_DIR / "repair_json.md"
    if not template_path.exists():
        return None
    id_rule = (
        f"The lesson 'id' and every 'lesson_id' field must exactly match '{expected_lesson_id}'."
        if expected_lesson_id
        else "Preserve valid IDs and ensure no duplicate IDs exist."
    )
    template = template_path.read_text(encoding="utf-8")
    replacements = {
        "EXPECTED_KIND": expected_kind,
        "EXPECTED_LESSON_ID_RULE": id_rule,
        "ERROR_LIST": format_issue_list(errors, "No blocking errors."),
        "WARNING_LIST": format_issue_list(warnings, "No warnings."),
        "BROKEN_OUTPUT": raw_output.strip(),
    }
    for key, val in replacements.items():
        template = template.replace(f"{{{{{key}}}}}", val)
    return template


def handle_failure(
    expected_kind: str,
    expected_lesson_id: str | None,
    errors: list[str],
    warnings: list[str],
    raw_output: str,
    no_repair_copy: bool,
) -> int:
    if no_repair_copy:
        return 1
    repair_prompt = build_repair_prompt(
        expected_kind=expected_kind,
        expected_lesson_id=expected_lesson_id,
        errors=errors,
        warnings=warnings,
        raw_output=raw_output,
    )
    if repair_prompt is None:
        return 1
    copied, msg = copy_text(repair_prompt)
    if copied:
        print(
            "\nRepair prompt copied to clipboard. "
            "Paste it back into the LLM chat, copy the fixed JSON, and rerun import."
        )
    else:
        print(f"\nFailed to copy repair prompt: {msg}")
    return 1


def normalize_payload(resolved_kind: str, data: dict) -> dict:
    if resolved_kind == "lesson":
        return LessonPayload.model_validate(data).model_dump()
    if resolved_kind == "skeleton":
        return CourseSkeleton.model_validate(data).model_dump()
    if resolved_kind == "course":
        return CoursePack.model_validate(data).model_dump()
    return data


def run_import(
    course_id: str,
    lesson_id: str | None = None,
    kind: str = "auto",
    use_clipboard: bool = False,
    file_path: Path | None = None,
    strict: bool = False,
    no_repair_copy: bool = False,
) -> int:
    if lesson_id and kind not in ("auto", "lesson"):
        print("ERROR: --lesson can only be used when importing kind 'lesson'.")
        return 1

    if use_clipboard:
        ok, raw_text = read_text()
        if not ok:
            print(f"ERROR: {raw_text}")
            return 1
        source_label = "clipboard"
    elif file_path is not None:
        if not file_path.exists():
            print(f"ERROR: Input file not found: {file_path}")
            return 1
        raw_text = file_path.read_text(encoding="utf-8-sig")
        source_label = str(file_path)
    else:
        print("ERROR: Pass either --clipboard or --file <path>.")
        return 1

    if not raw_text.strip():
        print(f"ERROR: Input from {source_label} is empty.")
        return 1

    expected_kind = "lesson" if lesson_id else kind
    cleaned = strip_json_text(raw_text)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError as err:
        errors = [
            f"JSON syntax error at line {err.lineno}, column {err.colno}: {err.msg}."
        ]
        print_report(source_label, expected_kind, {}, errors, [])
        return handle_failure(
            expected_kind=expected_kind,
            expected_lesson_id=lesson_id,
            errors=errors,
            warnings=[],
            raw_output=raw_text,
            no_repair_copy=no_repair_copy,
        )

    if not isinstance(parsed, dict):
        errors = ["JSON root value must be an object {...}."]
        print_report(source_label, expected_kind, {}, errors, [])
        return handle_failure(
            expected_kind=expected_kind,
            expected_lesson_id=lesson_id,
            errors=errors,
            warnings=[],
            raw_output=raw_text,
            no_repair_copy=no_repair_copy,
        )

    paths = get_course_paths(course_id)
    raw_dir = paths["raw"] if paths["raw"].exists() else None
    resolved_kind, stats, errors, warnings = validate_data(
        parsed,
        kind=expected_kind,
        raw_dir=raw_dir,
    )

    if lesson_id and resolved_kind == "lesson":
        actual_id = str(parsed.get("id", "")).strip()
        if actual_id != lesson_id:
            errors.append(
                f"Lesson ID in JSON is '{actual_id}', but import expected '{lesson_id}'."
            )

    print_report(source_label, resolved_kind, stats, errors, warnings)

    if errors or (strict and warnings):
        return handle_failure(
            expected_kind=resolved_kind,
            expected_lesson_id=lesson_id,
            errors=errors,
            warnings=warnings,
            raw_output=raw_text,
            no_repair_copy=no_repair_copy,
        )

    normalized = normalize_payload(resolved_kind, parsed)

    if resolved_kind == "lesson":
        target_id = lesson_id or str(normalized["id"]).strip()
        target_path = paths["lesson_cache"] / f"{target_id}.json"
    elif resolved_kind == "skeleton":
        target_path = paths["skeleton"]
    elif resolved_kind == "course":
        target_path = paths["course"]
    else:
        print(f"ERROR: Unsupported payload kind '{resolved_kind}'.")
        return 1

    existed = target_path.exists()
    target_path.parent.mkdir(parents=True, exist_ok=True)
    target_path.write_text(
        json.dumps(normalized, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    action = "Updated" if existed else "Saved"
    print(f"\n{action}: {target_path}")

    if resolved_kind == "lesson":
        target_id = lesson_id or str(normalized["id"]).strip()
        temp_slice = paths["outbox"] / f"{target_id}.pdf"
        if temp_slice.exists():
            temp_slice.unlink()
            print(f"Removed temporary PDF slice: {temp_slice}")

    return 0