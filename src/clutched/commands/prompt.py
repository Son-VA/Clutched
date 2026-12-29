import re
from pathlib import Path

from clutched.clipboard import copy_text
from clutched.config import PROMPTS_DIR, SPEC_DIR, get_course_paths, get_settings
from clutched.pdf_utils import (
    default_course_title,
    get_pdf_page_count,
    list_pdf_files,
    parse_page_range,
    to_slug,
    write_pdf_slice,
)
from clutched.schema import CourseSkeleton, SkeletonLesson


DEFAULT_DEPTH_VI = (
    "Explain intuition before formal definitions, write clear Vietnamese while keeping "
    "original English technical terms in parentheses, include step-by-step worked examples, "
    "and highlight common exam pitfalls."
)
DEFAULT_DEPTH_EN = (
    "Explain intuition before formal definitions, include step-by-step worked examples, "
    "and highlight common exam pitfalls."
)
DEFAULT_QUESTIONS = (
    "At least 4 mcq questions and 2 calculation questions if the lesson involves formulas."
)
TEMPLATE_TOKEN_RE = re.compile(r"\{\{([A-Z0-9_]+)\}\}")
SCHEMA_SECTION_RE = re.compile(
    r"## JSON Schema \(`lesson\.schema\.json`\)\s+```json.*?```\s*",
    re.DOTALL,
)


def render_template(template: str, values: dict[str, str]) -> str:
    return TEMPLATE_TOKEN_RE.sub(
        lambda match: values.get(match.group(1), match.group(0)),
        template,
    )


def format_bullets(items: list[str], empty_text: str) -> str:
    cleaned = [item.strip() for item in items if item.strip()]
    if not cleaned:
        return f"- {empty_text}"
    return "\n".join(f"- {item}" for item in cleaned)


def load_skeleton(skeleton_path: Path) -> CourseSkeleton:
    return CourseSkeleton.model_validate_json(skeleton_path.read_text(encoding="utf-8"))


def build_lesson_prompt_text(
    course_title: str,
    selected_lang: str,
    lesson_id: str,
    order: int,
    title: str,
    exam_weight: str,
    pdf_name: str,
    page_start: int,
    page_end: int,
    total_pages: int,
    key_topics: list[str],
    slide_gaps: list[str],
    extra_ref_lines: list[str],
    depth_note: str | None = None,
    question_targets: str | None = None,
    custom_notes: str | None = None,
    include_schema: bool = True,
) -> tuple[str, str]:
    template_path = PROMPTS_DIR / "generate_lesson.md"
    schema_path = SPEC_DIR / "lesson.schema.json"
    sample_path = SPEC_DIR / "sample_lesson.json"

    required_files = [template_path, sample_path]
    if include_schema:
        required_files.append(schema_path)
    for required_file in required_files:
        if not required_file.exists():
            raise FileNotFoundError(
                f"Missing required file {required_file}. "
                "Run 'uv run clutched spec' or check spec/prompts/."
            )

    slice_len = page_end - page_start + 1
    if page_start == 1 and page_end == total_pages:
        page_note = (
            f"The attached file is the full original PDF '{pdf_name}' "
            f"(pages 1 to {total_pages}). Use those exact page numbers in source_refs[].pages."
        )
    else:
        page_note = (
            f"The attached file is a slice containing original pages {page_start} to {page_end} of "
            f"'{pdf_name}' ({slice_len} pages total; page 1 of the attachment corresponds to "
            f"original page {page_start}). Always set source_refs[].file_id to '{pdf_name}' "
            f"(never the sliced filename) and map source_refs[].pages back to {page_start}..{page_end}."
        )

    lang_label = (
        "Vietnamese (keep technical terms in English in parentheses)"
        if selected_lang == "vi"
        else "English"
    )
    resolved_depth = (depth_note or "").strip() or (
        DEFAULT_DEPTH_VI if selected_lang == "vi" else DEFAULT_DEPTH_EN
    )
    resolved_questions = (question_targets or "").strip() or DEFAULT_QUESTIONS
    resolved_notes = (custom_notes or "").strip() or "None."
    schema_text = schema_path.read_text(encoding="utf-8").strip() if include_schema else ""

    prompt_text = render_template(
        template_path.read_text(encoding="utf-8"),
        {
            "LANGUAGE": lang_label,
            "COURSE_TITLE": course_title,
            "LESSON_ID": lesson_id,
            "LESSON_ORDER": str(order),
            "LESSON_TITLE": title,
            "EXAM_WEIGHT": exam_weight,
            "SOURCE_FILE_ID": pdf_name,
            "PAGE_RANGE_NOTE": page_note,
            "KEY_TOPICS": format_bullets(key_topics, "Cover all topics present in the attached document."),
            "SLIDE_GAPS": format_bullets(slide_gaps, "Identify and expand any terse slides or skipped steps."),
            "EXTRA_REFS": format_bullets(extra_ref_lines, "None."),
            "DEPTH_NOTE": resolved_depth,
            "QUESTION_TARGETS": resolved_questions,
            "CUSTOM_NOTES": resolved_notes,
            "LESSON_SCHEMA_JSON": schema_text,
            "SAMPLE_LESSON_JSON": sample_path.read_text(encoding="utf-8").strip(),
        },
    )
    if not include_schema:
        prompt_text = SCHEMA_SECTION_RE.sub("", prompt_text)
    return prompt_text, page_note


def print_course_overview(course_id: str) -> int:
    paths = get_course_paths(course_id)
    if paths["skeleton"].exists():
        skeleton = load_skeleton(paths["skeleton"])
        if not skeleton.lessons:
            print(f"Skeleton {paths['skeleton']} contains no lessons.")
            return 1
        print(f"=== LESSONS: {skeleton.title} ({course_id}) ===")
        first_pending: str | None = None
        for lesson in skeleton.lessons:
            done = (paths["lesson_cache"] / f"{lesson.id}.json").exists()
            status = "DONE" if done else "PENDING"
            if not done and first_pending is None:
                first_pending = lesson.id
            print(
                f"  [{status:<7}] {lesson.id} | p.{lesson.page_start}-{lesson.page_end} "
                f"({lesson.pdf_file}) | {lesson.title}"
            )
        suggested = first_pending or skeleton.lessons[0].id
        print(
            f"\nSuggested command:\n"
            f"  uv run clutched prompt --course {course_id} --lesson {suggested}"
        )
        return 0

    pdfs = list_pdf_files(paths["raw"])
    if not pdfs:
        print(
            f"No skeleton.json or PDF files found in: {paths['raw']}\n"
            "Place source PDFs inside the course raw/ directory first."
        )
        return 1

    print(f"No skeleton.json for '{course_id}'. PDFs found in raw/:")
    for pdf in pdfs:
        pages = get_pdf_page_count(pdf)
        print(f"  - {pdf.name} ({pages} pages)")
    first_pdf = pdfs[0]
    first_pages = get_pdf_page_count(first_pdf)
    sample_end = min(15, first_pages)
    sample_id = f"{to_slug(course_id, 12)}-01-{to_slug(first_pdf.stem, 16)}"
    print(
        f"\nGenerate a prompt directly without skeleton.json:\n"
        f"  uv run clutched prompt --course {course_id} --pdf \"{first_pdf.name}\" "
        f"--pages 1-{sample_end} --lesson {sample_id}"
    )
    return 0


def run_prompt(
    course_id: str,
    lesson_id: str | None = None,
    pdf_file: str | None = None,
    pages_spec: str = "all",
    title: str | None = None,
    order: int = 1,
    exam_weight: str = "high",
    lang: str | None = None,
    depth_note: str | None = None,
    question_targets: str | None = None,
    custom_notes: str | None = None,
    out_path: Path | None = None,
    no_copy: bool = False,
) -> int:
    if not lesson_id and not pdf_file:
        return print_course_overview(course_id)

    settings = get_settings()
    paths = get_course_paths(course_id)
    selected_lang = lang or settings.default_lang
    course_title = default_course_title(course_id)

    resolved_lesson: SkeletonLesson | None = None
    if pdf_file:
        src_pdf = paths["raw"] / pdf_file
        if not src_pdf.exists():
            print(f"ERROR: PDF not found in raw/: {src_pdf}")
            return 1
        total_pages = get_pdf_page_count(src_pdf)
        try:
            page_start, page_end = parse_page_range(pages_spec, total_pages)
        except ValueError as err:
            print(f"ERROR: {err}")
            return 1
        resolved_id = (
            lesson_id.strip()
            if lesson_id
            else f"{to_slug(course_id, 12)}-{order:02d}-{to_slug(src_pdf.stem, 18)}"
        )
        resolved_title = (title or "").strip() or src_pdf.stem
        resolved_weight = exam_weight
        resolved_order = order
        resolved_pdf_name = src_pdf.name
        key_topics: list[str] = []
        slide_gaps: list[str] = []
        extra_ref_lines: list[str] = []
    else:
        if not paths["skeleton"].exists():
            print(
                f"ERROR: Missing {paths['skeleton']}. "
                "Pass --pdf <filename.pdf> --pages 1-15 to target a file directly."
            )
            return 1
        skeleton = load_skeleton(paths["skeleton"])
        course_title = skeleton.title
        if not lang:
            selected_lang = skeleton.language
        for item in skeleton.lessons:
            if item.id == lesson_id:
                resolved_lesson = item
                break
        if resolved_lesson is None:
            print(f"ERROR: Lesson '{lesson_id}' not found in {paths['skeleton']}.")
            return 1
        src_pdf = paths["raw"] / resolved_lesson.pdf_file
        if not src_pdf.exists():
            print(f"ERROR: Source PDF not found in raw/: {src_pdf}")
            return 1
        total_pages = get_pdf_page_count(src_pdf)
        page_start = resolved_lesson.page_start
        page_end = resolved_lesson.page_end
        if page_start < 1 or page_end < page_start or page_end > total_pages:
            print(
                f"ERROR: Page range {page_start}-{page_end} is invalid for '{src_pdf.name}' "
                f"(1-{total_pages})."
            )
            return 1
        resolved_id = resolved_lesson.id
        resolved_title = (title or "").strip() or resolved_lesson.title
        resolved_weight = resolved_lesson.exam_weight
        resolved_order = resolved_lesson.order
        resolved_pdf_name = resolved_lesson.pdf_file
        key_topics = resolved_lesson.key_topics
        slide_gaps = resolved_lesson.slide_gaps
        extra_ref_lines = [
            f"{ref.file_id}: pages {', '.join(str(p) for p in ref.pages)}"
            for ref in resolved_lesson.extra_refs
        ]

    try:
        prompt_text, _ = build_lesson_prompt_text(
            course_title=course_title,
            selected_lang=selected_lang,
            lesson_id=resolved_id,
            order=resolved_order,
            title=resolved_title,
            exam_weight=resolved_weight,
            pdf_name=resolved_pdf_name,
            page_start=page_start,
            page_end=page_end,
            total_pages=total_pages,
            key_topics=key_topics,
            slide_gaps=slide_gaps,
            extra_ref_lines=extra_ref_lines,
            depth_note=depth_note,
            question_targets=question_targets,
            custom_notes=custom_notes,
            include_schema=True,
        )
    except FileNotFoundError as err:
        print(f"ERROR: {err}")
        return 1

    slice_len = page_end - page_start + 1
    if page_start == 1 and page_end == total_pages:
        attach_path = src_pdf
    else:
        attach_path = paths["outbox"] / f"{resolved_id}.pdf"
        write_pdf_slice(src_pdf, page_start, page_end, attach_path)

    if out_path is not None:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(prompt_text, encoding="utf-8")
        print(f"Saved prompt to: {out_path}")

    if not no_copy:
        copied, msg = copy_text(prompt_text)
        print(msg)
        if not copied and out_path is None:
            fallback_path = paths["outbox"] / f"{resolved_id}.prompt.txt"
            fallback_path.parent.mkdir(parents=True, exist_ok=True)
            fallback_path.write_text(prompt_text, encoding="utf-8")
            print(f"Saved fallback prompt file: {fallback_path}")

    print("\n=== READY TO SEND TO LLM ===")
    print(f"Lesson: {resolved_id} ({resolved_title})")
    print(f"Attach PDF: {attach_path} ({slice_len} pages)")
    print(f"Original source: {resolved_pdf_name} | pages {page_start}-{page_end}")
    print(
        "\nAfter the LLM responds, copy the full response and run:\n"
        f"  uv run clutched import --course {course_id} --lesson {resolved_id} --clipboard"
    )
    return 0