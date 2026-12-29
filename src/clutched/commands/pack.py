import json
import shutil
from pathlib import Path
from pydantic import BaseModel, Field

from clutched.commands.prompt import load_skeleton, render_template
from clutched.config import PROMPTS_DIR, WEB_COURSES_DIR, get_course_paths, get_settings
from clutched.llm.gemini import create_client, generate_structured
from clutched.pdf_utils import default_course_title, list_pdf_files
from clutched.schema import (
    SCHEMA_VERSION,
    CourseFeatures,
    CoursePack,
    LessonConnection,
    LessonPayload,
)
from clutched.validate import print_report, validate_data


class ConnectionPlan(BaseModel):
    connections: list[LessonConnection] = Field(
        default_factory=list,
        description="Meaningful prerequisite, extends, or contrasts_with links across lessons",
    )


def collect_referenced_pdfs(lessons: list[LessonPayload]) -> list[str]:
    names: list[str] = []
    seen: set[str] = set()
    for lesson in lessons:
        all_refs = list(lesson.source_refs)
        for block in lesson.blocks:
            all_refs.extend(block.source_refs)
        for formula in lesson.formulas:
            all_refs.extend(formula.source_refs)
        for item in lesson.glossary:
            all_refs.extend(item.source_refs)
        for question in lesson.questions:
            all_refs.extend(question.source_refs)
        for ref in all_refs:
            if ref.file_id not in seen:
                seen.add(ref.file_id)
                names.append(ref.file_id)
    return sorted(names)


def load_cached_lessons(cache_dir: Path) -> tuple[dict[str, LessonPayload], list[str]]:
    loaded: dict[str, LessonPayload] = {}
    errors: list[str] = []
    if not cache_dir.exists():
        return loaded, errors
    for path in sorted(cache_dir.glob("*.json"), key=lambda item: item.name.lower()):
        try:
            data = json.loads(path.read_text(encoding="utf-8-sig"))
            lesson = LessonPayload.model_validate(data)
            if lesson.id in loaded:
                errors.append(
                    f"Duplicate cached lesson ID '{lesson.id}' (seen again in {path.name})."
                )
                continue
            loaded[lesson.id] = lesson
        except Exception as err:  # noqa: BLE001
            errors.append(f"Invalid cached lesson '{path.name}': {err}")
    return loaded, errors


def filter_valid_connections(
    connections: list[LessonConnection],
    lesson_ids: set[str],
) -> list[LessonConnection]:
    cleaned: list[LessonConnection] = []
    seen_pairs: set[tuple[str, str, str]] = set()
    for conn in connections:
        if conn.from_lesson_id not in lesson_ids or conn.to_lesson_id not in lesson_ids:
            continue
        if conn.from_lesson_id == conn.to_lesson_id:
            continue
        key = (conn.from_lesson_id, conn.to_lesson_id, conn.relation)
        if key in seen_pairs:
            continue
        seen_pairs.add(key)
        cleaned.append(conn)
    return cleaned


def load_connections_cache(cache_path: Path, lesson_ids: set[str]) -> list[LessonConnection]:
    if not cache_path.exists():
        return []
    try:
        raw = json.loads(cache_path.read_text(encoding="utf-8-sig"))
        if not isinstance(raw, list):
            return []
        parsed = [LessonConnection.model_validate(item) for item in raw]
        return filter_valid_connections(parsed, lesson_ids)
    except Exception as err:  # noqa: BLE001
        print(f"[WARN] Ignoring invalid connections cache '{cache_path.name}': {err}")
        return []


def build_connections_via_api(
    course_title: str,
    language: str,
    lessons: list[LessonPayload],
    mode: str,
) -> list[LessonConnection]:
    template_path = PROMPTS_DIR / "build_connections.md"
    if not template_path.exists():
        raise RuntimeError(f"Missing prompt template: {template_path}")

    outline_lines = [
        f"- `{lesson.id}` (order {lesson.order}): {lesson.title} — {lesson.summary}"
        for lesson in lessons
    ]
    lang_label = "Vietnamese" if language == "vi" else "English"
    prompt_text = render_template(
        template_path.read_text(encoding="utf-8"),
        {
            "COURSE_TITLE": course_title,
            "LANGUAGE": lang_label,
            "LESSONS_OUTLINE": "\n".join(outline_lines),
        },
    )
    client = create_client()
    plan, used_model = generate_structured(
        client=client,
        contents=[prompt_text],
        schema_cls=ConnectionPlan,
        mode=mode,
    )
    lesson_ids = {lesson.id for lesson in lessons}
    cleaned = filter_valid_connections(plan.connections, lesson_ids)
    print(f"[OK] Generated {len(cleaned)} cross-lesson connections ({used_model}).")
    return cleaned


def copy_pdf_if_changed(src: Path, dst: Path) -> bool:
    if dst.exists():
        src_stat = src.stat()
        dst_stat = dst.stat()
        if src_stat.st_size == dst_stat.st_size and int(src_stat.st_mtime) == int(dst_stat.st_mtime):
            return False
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    return True


def rebuild_courses_index(web_courses_dir: Path) -> Path:
    web_courses_dir.mkdir(parents=True, exist_ok=True)
    entries: list[dict] = []
    for child in sorted(web_courses_dir.iterdir(), key=lambda item: item.name.lower()):
        if not child.is_dir():
            continue
        course_file = child / "course.json"
        if not course_file.exists():
            continue
        try:
            course = CoursePack.model_validate_json(course_file.read_text(encoding="utf-8-sig"))
        except Exception as err:  # noqa: BLE001
            print(f"[WARN] Skipping invalid published course '{course_file}': {err}")
            continue
        pdf_dir = child / "pdfs"
        pdf_count = len(list_pdf_files(pdf_dir)) if pdf_dir.exists() else 0
        entries.append(
            {
                "course_id": course.course_id,
                "title": course.title,
                "subtitle": course.subtitle,
                "language": course.language,
                "lesson_count": len(course.lessons),
                "formula_count": sum(len(lesson.formulas) for lesson in course.lessons),
                "glossary_count": sum(len(lesson.glossary) for lesson in course.lessons),
                "question_count": sum(len(lesson.questions) for lesson in course.lessons),
                "connection_count": len(course.connections),
                "pdf_count": pdf_count,
                "features": course.features.model_dump(),
                "course_url": f"/courses/{child.name}/course.json",
                "pdf_base_url": f"/courses/{child.name}/pdfs",
            }
        )
    entries.sort(key=lambda item: str(item["title"]).lower())
    index_path = web_courses_dir / "index.json"
    payload = {
        "schema_version": SCHEMA_VERSION,
        "courses": entries,
    }
    index_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return index_path


def run_pack(
    course_id: str,
    title: str | None = None,
    subtitle: str | None = None,
    lang: str | None = None,
    with_connections: bool = False,
    force_connections: bool = False,
    connections_mode: str = "fast",
    require_complete: bool = False,
    strict: bool = False,
    no_publish: bool = False,
) -> int:
    paths = get_course_paths(course_id)
    cached_map, load_errors = load_cached_lessons(paths["lesson_cache"])
    if load_errors:
        print("ERROR: Found invalid cached lesson files:")
        for err in load_errors:
            print(f"  - {err}")
        return 1

    if not cached_map:
        print(
            f"ERROR: No cached lessons found in: {paths['lesson_cache']}\n"
            f"Run 'uv run clutched expand --course {course_id}' or 'uv run clutched import' first."
        )
        return 1

    settings = get_settings()
    skeleton = load_skeleton(paths["skeleton"]) if paths["skeleton"].exists() else None
    raw_pdfs = list_pdf_files(paths["raw"])
    raw_pdf_names = [pdf.name for pdf in raw_pdfs]

    lessons: list[LessonPayload] = []
    missing_from_skeleton: list[str] = []

    if skeleton is not None:
        course_title = (title or "").strip() or skeleton.title
        selected_lang = lang or skeleton.language or settings.default_lang
        for skel_lesson in skeleton.lessons:
            if skel_lesson.id in cached_map:
                lessons.append(cached_map[skel_lesson.id])
            else:
                missing_from_skeleton.append(skel_lesson.id)
        skeleton_ids = {item.id for item in skeleton.lessons}
        extra_lessons = sorted(
            [item for lid, item in cached_map.items() if lid not in skeleton_ids],
            key=lambda item: (item.order, item.id),
        )
        if extra_lessons:
            print(
                f"[INFO] Including {len(extra_lessons)} extra cached lesson(s) not listed in skeleton.json: "
                + ", ".join(item.id for item in extra_lessons)
            )
            lessons.extend(extra_lessons)
        pdf_files: list[str] = []
        for name in [*skeleton.pdf_files, *raw_pdf_names]:
            if name not in pdf_files:
                pdf_files.append(name)
    else:
        course_title = (title or "").strip() or default_course_title(course_id)
        selected_lang = lang or settings.default_lang
        lessons = sorted(cached_map.values(), key=lambda item: (item.order, item.id))
        pdf_files = raw_pdf_names if raw_pdf_names else collect_referenced_pdfs(lessons)

    if missing_from_skeleton:
        msg = (
            f"Missing {len(missing_from_skeleton)} lesson(s) from skeleton.json: "
            + ", ".join(missing_from_skeleton)
        )
        if require_complete:
            print(f"ERROR: {msg}")
            return 1
        print(f"[WARN] {msg}")

    if not lessons:
        print("ERROR: No lessons available to pack.")
        return 1

    lesson_ids = {lesson.id for lesson in lessons}
    connections_cache = paths["connections_cache"]
    connections: list[LessonConnection] = []

    if with_connections:
        if len(lessons) < 2:
            print("[INFO] Skipping connections generation (need at least 2 lessons).")
        elif connections_cache.exists() and not force_connections:
            connections = load_connections_cache(connections_cache, lesson_ids)
            print(f"[SKIP] Loaded {len(connections)} cached connections from {connections_cache.name}")
        else:
            connections = build_connections_via_api(
                course_title=course_title,
                language=selected_lang,
                lessons=lessons,
                mode=connections_mode,
            )
            connections_cache.parent.mkdir(parents=True, exist_ok=True)
            connections_cache.write_text(
                json.dumps(
                    [conn.model_dump() for conn in connections],
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n",
                encoding="utf-8",
            )
    elif connections_cache.exists():
        connections = load_connections_cache(connections_cache, lesson_ids)

    features = CourseFeatures(
        has_formulas=any(bool(lesson.formulas) for lesson in lessons),
        has_glossary=any(bool(lesson.glossary) for lesson in lessons),
        has_calculations=any(
            question.kind == "calculation"
            for lesson in lessons
            for question in lesson.questions
        ),
        has_connections=bool(connections),
    )

    course = CoursePack(
        course_id=course_id.strip(),
        title=course_title,
        subtitle=(subtitle or "").strip() or None,
        language="en" if selected_lang == "en" else "vi",
        features=features,
        pdf_files=pdf_files,
        connections=connections,
        lessons=lessons,
    )
    payload = course.model_dump()
    raw_dir = paths["raw"] if paths["raw"].exists() else None
    resolved_kind, stats, errors, warnings = validate_data(
        payload,
        kind="course",
        raw_dir=raw_dir,
    )
    print_report(str(paths["course"]), resolved_kind, stats, errors, warnings)

    if errors or (strict and warnings):
        return 1

    paths["course"].parent.mkdir(parents=True, exist_ok=True)
    course_json_text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    paths["course"].write_text(course_json_text, encoding="utf-8")
    print(f"\nSaved: {paths['course']}")

    if no_publish:
        return 0

    paths["web_root"].mkdir(parents=True, exist_ok=True)
    paths["web_course"].write_text(course_json_text, encoding="utf-8")
    print(f"Published course JSON: {paths['web_course']}")

    copied_pdfs = 0
    if raw_pdfs:
        paths["web_pdfs"].mkdir(parents=True, exist_ok=True)
        for pdf in raw_pdfs:
            if copy_pdf_if_changed(pdf, paths["web_pdfs"] / pdf.name):
                copied_pdfs += 1
        print(f"Published PDFs: {copied_pdfs} updated, {len(raw_pdfs)} total in {paths['web_pdfs']}")

    index_path = rebuild_courses_index(WEB_COURSES_DIR)
    print(f"Updated course manifest: {index_path}")
    return 0