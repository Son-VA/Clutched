import hashlib
import json
import time
from pathlib import Path
from pydantic import BaseModel, Field

from clutched.commands.prompt import render_template
from clutched.config import PROMPTS_DIR, get_course_paths, get_settings
from clutched.llm.gemini import (
    create_client,
    delete_uploaded_file,
    generate_structured,
    upload_pdf,
)
from clutched.pdf_utils import (
    build_chunk_ranges,
    default_course_title,
    get_pdf_page_count,
    list_pdf_files,
    to_slug,
    write_pdf_slice,
)
from clutched.schema import CourseSkeleton, ExamWeight, SkeletonLesson
from clutched.validate import print_report, validate_data


class ChunkLesson(BaseModel):
    title: str = Field(description="Concise lesson title")
    exam_weight: ExamWeight = Field(description="Exam priority: high, medium, or low")
    local_page_start: int = Field(
        description="1-indexed starting page within the attached PDF slice"
    )
    local_page_end: int = Field(
        description="1-indexed ending page within the attached PDF slice"
    )
    key_topics: list[str] = Field(
        default_factory=list,
        description="Core headings, theorems, concepts, or algorithms covered",
    )
    slide_gaps: list[str] = Field(
        default_factory=list,
        description="Terse slides, missing intuition, or skipped steps needing expansion",
    )


class ChunkOutline(BaseModel):
    suggested_course_title: str = Field(
        default="",
        description="Course title if clearly visible on cover slides, otherwise empty string",
    )
    lessons: list[ChunkLesson] = Field(
        default_factory=list,
        description="Ordered lessons found in this slice",
    )


def chunk_cache_path(cache_dir: Path, pdf_path: Path, start: int, end: int) -> Path:
    name_hash = hashlib.sha1(pdf_path.name.encode("utf-8")).hexdigest()[:8]
    stem = f"{to_slug(pdf_path.stem, 24)}-{name_hash}_p{start:04d}-{end:04d}"
    return cache_dir / f"{stem}.json"


def load_cached_chunk(path: Path) -> ChunkOutline | None:
    if not path.exists():
        return None
    try:
        return ChunkOutline.model_validate_json(path.read_text(encoding="utf-8-sig"))
    except Exception as err:  # noqa: BLE001
        print(f"[WARN] Ignoring invalid chunk cache '{path.name}': {err}")
        return None


def clamp_slice_range(local_start: int, local_end: int, slice_len: int) -> tuple[int, int]:
    start = max(1, min(local_start, slice_len))
    end = max(1, min(local_end, slice_len))
    if end < start:
        start, end = end, start
    return start, end


def build_unique_lesson_id(
    course_prefix: str,
    order: int,
    title: str,
    used_ids: set[str],
) -> str:
    base = f"{course_prefix}-{order:02d}-{to_slug(title, 20)}"
    candidate = base
    suffix = 2
    while candidate in used_ids:
        candidate = f"{base}-{suffix}"
        suffix += 1
    used_ids.add(candidate)
    return candidate


def run_skeleton(
    course_id: str,
    title: str | None = None,
    lang: str | None = None,
    chunk_pages: int = 20,
    mode: str = "fast",
    force: bool = False,
    dry_run: bool = False,
) -> int:
    if chunk_pages < 1:
        print("ERROR: --chunk-pages must be >= 1.")
        return 1

    template_path = PROMPTS_DIR / "build_skeleton.md"
    if not template_path.exists():
        print(f"ERROR: Missing prompt template: {template_path}")
        return 1

    paths = get_course_paths(course_id)
    pdfs = list_pdf_files(paths["raw"])
    if not pdfs:
        print(
            f"ERROR: No PDF files found in: {paths['raw']}\n"
            "Place source PDFs inside the course raw/ directory first."
        )
        return 1

    settings = get_settings()
    selected_lang = lang or settings.default_lang
    fallback_title = (title or "").strip() or default_course_title(course_id)
    lang_label = (
        "Vietnamese (keep standard English technical terms accurate)"
        if selected_lang == "vi"
        else "English"
    )

    jobs: list[tuple[Path, int, int, int, Path]] = []
    for pdf in pdfs:
        total_pages = get_pdf_page_count(pdf)
        for start, end in build_chunk_ranges(total_pages, chunk_pages):
            cache_file = chunk_cache_path(paths["skeleton_cache"], pdf, start, end)
            jobs.append((pdf, start, end, total_pages, cache_file))

    print(f"=== SKELETON PLAN: {course_id} ===")
    print(f"PDFs: {len(pdfs)} | Chunks: {len(jobs)} (max {chunk_pages} pages/chunk) | Mode: {mode}")
    for pdf, start, end, total_pages, cache_file in jobs:
        state = "CACHED" if (cache_file.exists() and not force) else "CALL"
        print(f"  [{state:<6}] {pdf.name} | p.{start}-{end}/{total_pages}")

    if dry_run:
        print("\nDry run complete. No API requests were sent.")
        return 0

    template_text = template_path.read_text(encoding="utf-8")
    needs_api = any(force or not cache_file.exists() for _, _, _, _, cache_file in jobs)
    client = create_client() if needs_api else None

    chunk_results: list[tuple[Path, int, int, ChunkOutline]] = []
    paths["skeleton_cache"].mkdir(parents=True, exist_ok=True)
    called_count = 0

    for idx, (pdf, start, end, total_pages, cache_file) in enumerate(jobs):
        outline = None if force else load_cached_chunk(cache_file)
        if outline is not None:
            print(f"[SKIP] {pdf.name} p.{start}-{end} (cached: {len(outline.lessons)} lessons)")
            chunk_results.append((pdf, start, end, outline))
            continue

        if client is None:
            client = create_client()

        if called_count > 0 and settings.request_delay_sec > 0:
            print(f"Waiting {settings.request_delay_sec:.0f}s before next request...")
            time.sleep(settings.request_delay_sec)

        slice_len = end - start + 1
        prompt_text = render_template(
            template_text,
            {
                "COURSE_TITLE": fallback_title,
                "LANGUAGE": lang_label,
                "PDF_FILE": pdf.name,
                "ORIG_PAGE_START": str(start),
                "ORIG_PAGE_END": str(end),
                "SLICE_PAGE_COUNT": str(slice_len),
            },
        )

        temp_slice: Path | None = None
        uploaded = None
        try:
            if start == 1 and end == total_pages:
                upload_path = pdf
            else:
                temp_slice = paths["outbox"] / f"_skel_{cache_file.stem}.pdf"
                write_pdf_slice(pdf, start, end, temp_slice)
                upload_path = temp_slice

            print(f"\n[{idx + 1}/{len(jobs)}] Uploading {pdf.name} p.{start}-{end}...")
            uploaded = upload_pdf(client, upload_path)
            outline, used_model = generate_structured(
                client=client,
                contents=[uploaded, prompt_text],
                schema_cls=ChunkOutline,
                mode=mode,
            )
            called_count += 1
            cache_file.write_text(
                json.dumps(outline.model_dump(), ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            print(
                f"[OK] Saved chunk ({used_model}): {len(outline.lessons)} lessons -> {cache_file.name}"
            )
        finally:
            if uploaded is not None:
                delete_uploaded_file(client, uploaded)
            if temp_slice is not None:
                temp_slice.unlink(missing_ok=True)

        chunk_results.append((pdf, start, end, outline))

    suggested_title = ""
    for _, _, _, outline in chunk_results:
        candidate = outline.suggested_course_title.strip()
        if candidate:
            suggested_title = candidate
            break
    course_title = (title or "").strip() or suggested_title or default_course_title(course_id)
    course_prefix = to_slug(course_id, 12)
    used_ids: set[str] = set()
    lessons: list[SkeletonLesson] = []
    order = 1

    for pdf, start, end, outline in chunk_results:
        slice_len = end - start + 1
        for item in outline.lessons:
            local_start, local_end = clamp_slice_range(
                item.local_page_start,
                item.local_page_end,
                slice_len,
            )
            orig_start = start + local_start - 1
            orig_end = start + local_end - 1
            lesson_title = item.title.strip() or f"{pdf.stem} ({orig_start}-{orig_end})"
            lesson_id = build_unique_lesson_id(course_prefix, order, lesson_title, used_ids)
            lessons.append(
                SkeletonLesson(
                    id=lesson_id,
                    order=order,
                    title=lesson_title,
                    exam_weight=item.exam_weight,
                    pdf_file=pdf.name,
                    page_start=orig_start,
                    page_end=orig_end,
                    key_topics=[topic.strip() for topic in item.key_topics if topic.strip()],
                    slide_gaps=[gap.strip() for gap in item.slide_gaps if gap.strip()],
                )
            )
            order += 1

    if not lessons:
        print("\nERROR: No lessons were extracted from any PDF chunk. skeleton.json was not written.")
        return 1

    skeleton = CourseSkeleton(
        course_id=course_id.strip(),
        title=course_title,
        language="en" if selected_lang == "en" else "vi",
        pdf_files=[pdf.name for pdf in pdfs],
        lessons=lessons,
    )
    payload = skeleton.model_dump()
    resolved_kind, stats, errors, warnings = validate_data(
        payload,
        kind="skeleton",
        raw_dir=paths["raw"],
    )
    print("")
    print_report(str(paths["skeleton"]), resolved_kind, stats, errors, warnings)
    if errors:
        return 1

    paths["skeleton"].parent.mkdir(parents=True, exist_ok=True)
    paths["skeleton"].write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"\nSaved: {paths['skeleton']}")
    print(
        "Review and edit lesson boundaries if needed, then run:\n"
        f"  uv run clutched expand --course {course_id}"
    )
    return 0