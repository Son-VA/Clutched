import json
import re
from pathlib import Path
from pydantic import ValidationError

from clutched.schema import (
    CoursePack,
    CourseSkeleton,
    FormulaItem,
    GlossaryItem,
    LessonPayload,
    QuestionItem,
    SourceRef,
)

INLINE_MATH = chr(36)
BLOCK_MATH = chr(36) * 2
CODE_FENCE = chr(96) * 3


def strip_code_segments(text: str) -> str:
    without_fences = re.sub(r"```.*?```", "", text, flags=re.DOTALL)
    return re.sub(r"`[^`\n]*`", "", without_fences)


def contains_unescaped_dollar(text: str) -> bool:
    idx = 0
    length = len(text)
    while idx < length:
        if text[idx] == "\\":
            idx += 2
            continue
        if text[idx] == INLINE_MATH:
            return True
        idx += 1
    return False


def check_braces_balanced(text: str) -> bool:
    depth = 0
    idx = 0
    length = len(text)
    while idx < length:
        ch = text[idx]
        if ch == "\\":
            idx += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth < 0:
                return False
        idx += 1
    return depth == 0


def check_dollar_balanced(text: str) -> bool:
    prose_only = strip_code_segments(text)
    cleaned: list[str] = []
    idx = 0
    length = len(prose_only)
    while idx < length:
        if prose_only[idx] == "\\":
            idx += 2
            continue
        cleaned.append(prose_only[idx])
        idx += 1
    plain = "".join(cleaned)
    if plain.count(BLOCK_MATH) % 2 != 0:
        return False
    return plain.replace(BLOCK_MATH, "").count(INLINE_MATH) % 2 == 0


def check_markdown_math(text: str | None, location: str, warnings: list[str]) -> None:
    if text and not check_dollar_balanced(text):
        warnings.append(
            f"{location}: Unbalanced '{INLINE_MATH}' or '{BLOCK_MATH}' math delimiters (may break KaTeX rendering)."
        )


def check_unique_ids(items: list, label: str, errors: list[str]) -> set[str]:
    seen: set[str] = set()
    for item in items:
        item_id = getattr(item, "id", "").strip()
        if not item_id:
            errors.append(f"{label}: Item has an empty 'id' field.")
            continue
        if item_id in seen:
            errors.append(f"{label}: Duplicate id '{item_id}'.")
        seen.add(item_id)
    return seen


def get_pdf_page_count(
    file_id: str,
    raw_dir: Path,
    cache: dict[str, int | None],
    warnings: list[str],
) -> int | None:
    if file_id in cache:
        return cache[file_id]
    pdf_path = raw_dir / file_id
    if not pdf_path.exists():
        warnings.append(f"Source PDF not found for page-count verification: {pdf_path}")
        cache[file_id] = None
        return None
    try:
        import pymupdf
        with pymupdf.open(pdf_path) as doc:
            page_count = doc.page_count
        cache[file_id] = page_count
        return page_count
    except Exception as err:
        warnings.append(f"Could not read PDF '{file_id}': {err}")
        cache[file_id] = None
        return None


def validate_source_refs(
    refs: list[SourceRef],
    location: str,
    allowed_pdfs: set[str] | None,
    raw_dir: Path | None,
    page_cache: dict[str, int | None],
    errors: list[str],
    warnings: list[str],
) -> None:
    for ref in refs:
        if allowed_pdfs is not None and ref.file_id not in allowed_pdfs:
            errors.append(
                f"{location}: Referenced file '{ref.file_id}' is not listed in pdf_files."
            )
        if raw_dir is not None:
            total = get_pdf_page_count(ref.file_id, raw_dir, page_cache, warnings)
            if total is not None:
                out_of_range = [p for p in ref.pages if p > total]
                if out_of_range:
                    errors.append(
                        f"{location}: Page numbers {out_of_range} exceed total {total} pages in '{ref.file_id}'."
                    )


def validate_formulas(
    formulas: list[FormulaItem],
    expected_lesson_id: str | None,
    allowed_pdfs: set[str] | None,
    raw_dir: Path | None,
    page_cache: dict[str, int | None],
    errors: list[str],
    warnings: list[str],
) -> None:
    for formula in formulas:
        loc = f"Formula '{formula.id}'"
        if expected_lesson_id is not None and formula.lesson_id != expected_lesson_id:
            errors.append(
                f"{loc}: lesson_id is '{formula.lesson_id}' but belongs to lesson '{expected_lesson_id}'."
            )
        raw_latex = formula.latex.strip()
        if not raw_latex:
            warnings.append(f"{loc}: Field 'latex' is empty.")
        else:
            if contains_unescaped_dollar(raw_latex):
                warnings.append(
                    f"{loc}: Field 'latex' contains unescaped '{INLINE_MATH}' delimiters (KaTeX expects pure LaTeX)."
                )
            if not check_braces_balanced(raw_latex):
                warnings.append(f"{loc}: Unbalanced '{{' and '}}' braces in 'latex'.")
        check_markdown_math(formula.variables_md, f"{loc} (variables_md)", warnings)
        check_markdown_math(formula.when_to_use, f"{loc} (when_to_use)", warnings)
        validate_source_refs(
            formula.source_refs, loc, allowed_pdfs, raw_dir, page_cache, errors, warnings
        )


def validate_glossary(
    glossary: list[GlossaryItem],
    expected_lesson_id: str | None,
    allowed_pdfs: set[str] | None,
    raw_dir: Path | None,
    page_cache: dict[str, int | None],
    errors: list[str],
    warnings: list[str],
) -> None:
    for item in glossary:
        loc = f"Glossary '{item.id}'"
        if expected_lesson_id is not None and item.lesson_id != expected_lesson_id:
            errors.append(
                f"{loc}: lesson_id is '{item.lesson_id}' but belongs to lesson '{expected_lesson_id}'."
            )
        if not item.term_en.strip() or not item.term_vi.strip():
            warnings.append(f"{loc}: Both term_en and term_vi should be non-empty.")
        if not item.definition.strip():
            warnings.append(f"{loc}: Definition is empty.")
        validate_source_refs(
            item.source_refs, loc, allowed_pdfs, raw_dir, page_cache, errors, warnings
        )


def validate_questions(
    questions: list[QuestionItem],
    expected_lesson_id: str | None,
    allowed_pdfs: set[str] | None,
    raw_dir: Path | None,
    page_cache: dict[str, int | None],
    errors: list[str],
    warnings: list[str],
) -> None:
    for question in questions:
        loc = f"Question '{question.id}'"
        if expected_lesson_id is not None and question.lesson_id != expected_lesson_id:
            errors.append(
                f"{loc}: lesson_id is '{question.lesson_id}' but belongs to lesson '{expected_lesson_id}'."
            )
        check_markdown_math(question.prompt_md, f"{loc} (prompt_md)", warnings)
        check_markdown_math(question.answer_md, f"{loc} (answer_md)", warnings)
        check_markdown_math(question.solution_steps_md, f"{loc} (solution_steps_md)", warnings)
        if not question.answer_md.strip():
            warnings.append(f"{loc}: Missing short final answer in 'answer_md'.")
        if not question.solution_steps_md.strip():
            warnings.append(f"{loc}: Missing solution steps in 'solution_steps_md'.")
        if question.kind == "mcq":
            normalized = [opt.strip().lower() for opt in question.options]
            if any(not opt for opt in normalized):
                warnings.append(f"{loc}: MCQ contains an empty option.")
            if len(set(normalized)) < len(normalized):
                warnings.append(f"{loc}: MCQ contains duplicate options.")
            for idx, opt in enumerate(question.options, start=1):
                check_markdown_math(opt, f"{loc} (options[{idx}])", warnings)
        else:
            if question.options:
                warnings.append(f"{loc}: Calculation question should use an empty 'options' list [].")
            if question.correct_option_index is not None:
                warnings.append(f"{loc}: Calculation question should set 'correct_option_index' to null.")
        validate_source_refs(
            question.source_refs, loc, allowed_pdfs, raw_dir, page_cache, errors, warnings
        )


def validate_lesson(
    lesson: LessonPayload,
    allowed_pdfs: set[str] | None,
    raw_dir: Path | None,
    page_cache: dict[str, int | None],
    errors: list[str],
    warnings: list[str],
) -> None:
    loc = f"Lesson '{lesson.id}'"
    if lesson.order < 1:
        warnings.append(f"{loc}: 'order' should be >= 1.")
    if not lesson.blocks:
        warnings.append(f"{loc}: No knowledge entries in 'blocks'.")
    if not lesson.questions:
        warnings.append(f"{loc}: No items in 'questions'.")
    validate_source_refs(lesson.source_refs, loc, allowed_pdfs, raw_dir, page_cache, errors, warnings)
    for idx, block in enumerate(lesson.blocks, start=1):
        block_loc = f"{loc} -> block {idx} ('{block.title}')"
        check_markdown_math(block.intuition, f"{block_loc} (intuition)", warnings)
        check_markdown_math(block.summary_md, f"{block_loc} (summary_md)", warnings)
        check_markdown_math(block.worked_example_md, f"{block_loc} (worked_example_md)", warnings)
        check_markdown_math(block.exam_pitfall, f"{block_loc} (exam_pitfall)", warnings)
        validate_source_refs(block.source_refs, block_loc, allowed_pdfs, raw_dir, page_cache, errors, warnings)
    validate_formulas(lesson.formulas, lesson.id, allowed_pdfs, raw_dir, page_cache, errors, warnings)
    validate_glossary(lesson.glossary, lesson.id, allowed_pdfs, raw_dir, page_cache, errors, warnings)
    validate_questions(lesson.questions, lesson.id, allowed_pdfs, raw_dir, page_cache, errors, warnings)


def detect_kind(data: dict) -> str:
    if "lessons" in data:
        lessons = data.get("lessons")
        if isinstance(lessons, list) and lessons and isinstance(lessons[0], dict):
            if "page_start" in lessons[0] or "pdf_file" in lessons[0]:
                return "skeleton"
            return "course"
        if any(key in data for key in ("features", "connections", "subtitle")):
            return "course"
        if "course_id" in data and "pdf_files" in data:
            return "skeleton"
    if any(key in data for key in ("blocks", "questions", "formulas")):
        return "lesson"
    raise ValueError(
        "Could not auto-detect payload kind. Pass --kind course, --kind lesson, or --kind skeleton."
    )


def strip_json_text(raw: str) -> str:
    text = raw.lstrip("\ufeff").strip()
    if not text:
        return text
    if text.startswith("{") and text.endswith("}"):
        return text

    lines = text.splitlines()
    open_idx: int | None = None
    fence_len = 0
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if open_idx is None:
            match = re.fullmatch(r"(`{3,})(?:json)?", stripped, re.IGNORECASE)
            if match:
                open_idx = idx
                fence_len = len(match.group(1))
            continue
        if re.fullmatch(r"`{" + str(fence_len) + r",}", stripped):
            candidate = "\n".join(lines[open_idx + 1 : idx]).strip()
            if candidate.startswith("{") and candidate.endswith("}"):
                return candidate
            open_idx = None
            fence_len = 0

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end != -1 and end > start:
        return text[start : end + 1]
    return text


def validate_data(
    data: dict,
    kind: str = "auto",
    raw_dir: Path | None = None,
) -> tuple[str, dict[str, int], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, int] = {}
    page_cache: dict[str, int | None] = {}

    if kind == "auto":
        try:
            resolved_kind = detect_kind(data)
        except ValueError as err:
            return "unknown", stats, [str(err)], warnings
    else:
        resolved_kind = kind

    try:
        if resolved_kind == "course":
            course = CoursePack.model_validate(data)
            if len(set(course.pdf_files)) < len(course.pdf_files):
                warnings.append("pdf_files list contains duplicate filenames.")
            allowed_pdfs = set(course.pdf_files)
            lesson_ids = check_unique_ids(course.lessons, "Course lessons", errors)
            orders = [lesson.order for lesson in course.lessons]
            if len(set(orders)) < len(orders):
                warnings.append("Duplicate lesson 'order' values found.")

            all_formulas = [f for lesson in course.lessons for f in lesson.formulas]
            all_glossary = [g for lesson in course.lessons for g in lesson.glossary]
            all_questions = [q for lesson in course.lessons for q in lesson.questions]
            check_unique_ids(all_formulas, "Course formulas", errors)
            check_unique_ids(all_glossary, "Course glossary", errors)
            check_unique_ids(all_questions, "Course questions", errors)

            for lesson in course.lessons:
                validate_lesson(lesson, allowed_pdfs, raw_dir, page_cache, errors, warnings)

            for idx, conn in enumerate(course.connections, start=1):
                if conn.from_lesson_id not in lesson_ids:
                    errors.append(
                        f"Connection {idx}: from_lesson_id '{conn.from_lesson_id}' does not exist."
                    )
                if conn.to_lesson_id not in lesson_ids:
                    errors.append(
                        f"Connection {idx}: to_lesson_id '{conn.to_lesson_id}' does not exist."
                    )
                if conn.from_lesson_id == conn.to_lesson_id:
                    warnings.append(
                        f"Connection {idx}: Lesson '{conn.from_lesson_id}' references itself."
                    )

            stats = {
                "lessons": len(course.lessons),
                "blocks": sum(len(lesson.blocks) for lesson in course.lessons),
                "formulas": len(all_formulas),
                "glossary": len(all_glossary),
                "questions": len(all_questions),
                "connections": len(course.connections),
            }

        elif resolved_kind == "lesson":
            lesson = LessonPayload.model_validate(data)
            check_unique_ids(lesson.formulas, f"Lesson '{lesson.id}' formulas", errors)
            check_unique_ids(lesson.glossary, f"Lesson '{lesson.id}' glossary", errors)
            check_unique_ids(lesson.questions, f"Lesson '{lesson.id}' questions", errors)
            validate_lesson(lesson, None, raw_dir, page_cache, errors, warnings)
            stats = {
                "blocks": len(lesson.blocks),
                "formulas": len(lesson.formulas),
                "glossary": len(lesson.glossary),
                "questions": len(lesson.questions),
            }

        elif resolved_kind == "skeleton":
            skeleton = CourseSkeleton.model_validate(data)
            if len(set(skeleton.pdf_files)) < len(skeleton.pdf_files):
                warnings.append("pdf_files list contains duplicate filenames.")
            allowed_pdfs = set(skeleton.pdf_files)
            check_unique_ids(skeleton.lessons, "Skeleton lessons", errors)
            orders = [lesson.order for lesson in skeleton.lessons]
            if len(set(orders)) < len(orders):
                warnings.append("Duplicate lesson 'order' values found in skeleton.")
            for lesson in skeleton.lessons:
                loc = f"Skeleton lesson '{lesson.id}'"
                if lesson.order < 1:
                    warnings.append(f"{loc}: 'order' should be >= 1.")
                if lesson.pdf_file not in allowed_pdfs:
                    errors.append(
                        f"{loc}: pdf_file '{lesson.pdf_file}' is not listed in pdf_files."
                    )
                if raw_dir is not None:
                    total = get_pdf_page_count(lesson.pdf_file, raw_dir, page_cache, warnings)
                    if total is not None and lesson.page_end > total:
                        errors.append(
                            f"{loc}: Page range {lesson.page_start}-{lesson.page_end} exceeds total {total} pages in '{lesson.pdf_file}'."
                        )
                validate_source_refs(
                    lesson.extra_refs,
                    f"{loc} (extra_refs)",
                    allowed_pdfs,
                    raw_dir,
                    page_cache,
                    errors,
                    warnings,
                )
            stats = {
                "pdf_files": len(skeleton.pdf_files),
                "lessons": len(skeleton.lessons),
            }
        else:
            errors.append(f"Unsupported validation kind: {resolved_kind}")

    except ValidationError as err:
        for item in err.errors():
            field_path = ".".join(str(part) for part in item["loc"])
            errors.append(f"Schema error at '{field_path}': {item['msg']}")

    return resolved_kind, stats, errors, warnings


def validate_file(
    file_path: Path,
    kind: str = "auto",
    raw_dir: Path | None = None,
) -> tuple[str, dict[str, int], list[str], list[str]]:
    if not file_path.exists():
        return kind, {}, [f"File not found: {file_path}"], []
    raw = file_path.read_text(encoding="utf-8-sig").strip()
    if raw.startswith(CODE_FENCE):
        return (
            kind,
            {},
            [
                (
                    f"JSON file contains markdown code fences ({CODE_FENCE}json ... {CODE_FENCE}). "
                    "Use 'clutched import' or remove the fence lines."
                )
            ],
            [],
        )
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as err:
        return (
            kind,
            {},
            [f"JSON syntax error at line {err.lineno}, column {err.colno}: {err.msg}"],
            [],
        )
    if not isinstance(data, dict):
        return kind, {}, ["JSON root value must be an object {...}."], []
    return validate_data(data, kind=kind, raw_dir=raw_dir)


def print_report(
    source_label: str,
    resolved_kind: str,
    stats: dict[str, int],
    errors: list[str],
    warnings: list[str],
) -> None:
    print(f"Source: {source_label}")
    print(f"Kind: {resolved_kind}")
    if stats:
        summary = ", ".join(f"{value} {key}" for key, value in stats.items())
        print(f"Stats: {summary}")
    if errors:
        print(f"\n[ERRORS] ({len(errors)}) — must be fixed before loading into web:")
        for err in errors:
            print(f"  - {err}")
    if warnings:
        print(f"\n[WARNINGS] ({len(warnings)}) — recommended to review:")
        for warn in warnings:
            print(f"  - {warn}")
    if not errors and not warnings:
        print("\nOK! Payload is valid with no errors or warnings.")
    elif not errors:
        print("\nPASS! No blocking errors (review warnings above).")