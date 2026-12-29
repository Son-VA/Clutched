import json
import time
from pathlib import Path

from clutched.commands.import_cmd import build_repair_prompt
from clutched.commands.prompt import build_lesson_prompt_text, load_skeleton
from clutched.config import get_course_paths, get_settings
from clutched.llm.gemini import (
    create_client,
    delete_uploaded_file,
    generate_structured,
    upload_pdf,
)
from clutched.pdf_utils import get_pdf_page_count, write_pdf_slice
from clutched.schema import LessonPayload, SkeletonLesson, SourceRef
from clutched.validate import print_report, validate_data


def collect_lesson_source_refs(
    lesson: LessonPayload,
) -> list[tuple[str, list[SourceRef]]]:
    groups: list[tuple[str, list[SourceRef]]] = [
        (f"Lesson '{lesson.id}'", lesson.source_refs)
    ]
    for idx, block in enumerate(lesson.blocks, start=1):
        groups.append(
            (f"Lesson '{lesson.id}' -> block {idx} ('{block.title}')", block.source_refs)
        )
    for formula in lesson.formulas:
        groups.append((f"Formula '{formula.id}'", formula.source_refs))
    for item in lesson.glossary:
        groups.append((f"Glossary '{item.id}'", item.source_refs))
    for question in lesson.questions:
        groups.append((f"Question '{question.id}'", question.source_refs))
    return groups


def check_lesson_constraints(
    lesson: LessonPayload,
    expected: SkeletonLesson,
    allowed_pdfs: set[str],
    errors: list[str],
) -> None:
    if lesson.id != expected.id:
        errors.append(
            f"Lesson ID in JSON is '{lesson.id}', but expected '{expected.id}'."
        )
    if lesson.order != expected.order:
        errors.append(
            f"Lesson order in JSON is {lesson.order}, but expected {expected.order}."
        )
    for loc, refs in collect_lesson_source_refs(lesson):
        for ref in refs:
            if ref.file_id not in allowed_pdfs:
                errors.append(
                    f"{loc}: Referenced file '{ref.file_id}' is not listed in skeleton pdf_files."
                )


def is_cache_valid(
    cache_path: Path,
    expected: SkeletonLesson,
    allowed_pdfs: set[str],
    raw_dir: Path,
) -> tuple[bool, str]:
    if not cache_path.exists():
        return False, "missing"
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            return False, "root JSON is not an object"
        _, _, errors, _ = validate_data(data, kind="lesson", raw_dir=raw_dir)
        if errors:
            return False, errors[0]
        lesson = LessonPayload.model_validate(data)
        constraint_errors: list[str] = []
        check_lesson_constraints(lesson, expected, allowed_pdfs, constraint_errors)
        if constraint_errors:
            return False, constraint_errors[0]
        return True, "ok"
    except Exception as err:  # noqa: BLE001
        return False, str(err)


def run_expand(
    course_id: str,
    lesson_id: str | None = None,
    limit: int | None = None,
    mode: str = "deep",
    lang: str | None = None,
    depth_note: str | None = None,
    question_targets: str | None = None,
    custom_notes: str | None = None,
    force: bool = False,
    strict: bool = False,
    dry_run: bool = False,
) -> int:
    if limit is not None and limit < 1:
        print("ERROR: --limit must be >= 1.")
        return 1

    paths = get_course_paths(course_id)
    if not paths["skeleton"].exists():
        print(
            f"ERROR: Missing {paths['skeleton']}.\n"
            f"Run 'uv run clutched skeleton --course {course_id}' first, "
            "or use 'clutched prompt' + 'clutched import' for manual web chat."
        )
        return 1

    skeleton = load_skeleton(paths["skeleton"])
    if not skeleton.lessons:
        print(f"ERROR: Skeleton {paths['skeleton']} contains no lessons.")
        return 1

    if lesson_id:
        targets = [item for item in skeleton.lessons if item.id == lesson_id]
        if not targets:
            print(f"ERROR: Lesson '{lesson_id}' not found in {paths['skeleton']}.")
            return 1
    else:
        targets = list(skeleton.lessons)

    settings = get_settings()
    selected_lang = lang or skeleton.language or settings.default_lang
    allowed_pdfs = set(skeleton.pdf_files)
    pending: list[SkeletonLesson] = []
    skipped = 0

    print(f"=== EXPAND PLAN: {skeleton.title} ({course_id}) ===")
    print(f"Language: {selected_lang} | Mode: {mode} | Lessons selected: {len(targets)}")

    for item in targets:
        cache_path = paths["lesson_cache"] / f"{item.id}.json"
        if not force and cache_path.exists():
            ok, reason = is_cache_valid(cache_path, item, allowed_pdfs, paths["raw"])
            if ok:
                skipped += 1
                print(f"  [SKIP]  {item.id} | cached")
                continue
            print(f"  [REGEN] {item.id} | invalid cache: {reason}")
        else:
            print(f"  [CALL]  {item.id} | {item.pdf_file} p.{item.page_start}-{item.page_end}")
        pending.append(item)

    if limit is not None and len(pending) > limit:
        print(f"Limiting this run to {limit} of {len(pending)} pending lessons (--limit {limit}).")
        pending = pending[:limit]

    if dry_run:
        print(f"\nDry run complete. Pending calls: {len(pending)} | Cached skipped: {skipped}")
        return 0

    if not pending:
        print(
            "\nAll selected lessons are already cached and valid.\n"
            f"Run 'uv run clutched pack --course {course_id}' to build course.json."
        )
        return 0

    client = create_client()
    paths["lesson_cache"].mkdir(parents=True, exist_ok=True)
    saved_count = 0
    failed_ids: list[str] = []

    for idx, item in enumerate(pending):
        if idx > 0 and settings.request_delay_sec > 0:
            print(f"\nWaiting {settings.request_delay_sec:.0f}s before next lesson...")
            time.sleep(settings.request_delay_sec)

        src_pdf = paths["raw"] / item.pdf_file
        if not src_pdf.exists():
            print(f"\nERROR: Source PDF not found for '{item.id}': {src_pdf}")
            failed_ids.append(item.id)
            continue

        total_pages = get_pdf_page_count(src_pdf)
        if item.page_start < 1 or item.page_end < item.page_start or item.page_end > total_pages:
            print(
                f"\nERROR: Page range {item.page_start}-{item.page_end} is out of bounds "
                f"for '{item.pdf_file}' (1-{total_pages})."
            )
            failed_ids.append(item.id)
            continue

        prompt_text, page_note = build_lesson_prompt_text(
            course_title=skeleton.title,
            selected_lang=selected_lang,
            lesson_id=item.id,
            order=item.order,
            title=item.title,
            exam_weight=item.exam_weight,
            pdf_name=item.pdf_file,
            page_start=item.page_start,
            page_end=item.page_end,
            total_pages=total_pages,
            key_topics=item.key_topics,
            slide_gaps=item.slide_gaps,
            extra_ref_lines=[
                f"{ref.file_id}: pages {', '.join(str(p) for p in ref.pages)}"
                for ref in item.extra_refs
            ],
            depth_note=depth_note,
            question_targets=question_targets,
            custom_notes=custom_notes,
            include_schema=False,
        )
        _ = page_note

        temp_slice: Path | None = None
        uploaded = None
        try:
            if item.page_start == 1 and item.page_end == total_pages:
                upload_path = src_pdf
            else:
                temp_slice = paths["outbox"] / f"_exp_{item.id}.pdf"
                write_pdf_slice(src_pdf, item.page_start, item.page_end, temp_slice)
                upload_path = temp_slice

            print(
                f"\n[{idx + 1}/{len(pending)}] Expanding '{item.id}' "
                f"({item.pdf_file} p.{item.page_start}-{item.page_end})..."
            )
            uploaded = upload_pdf(client, upload_path)
            lesson, used_model = generate_structured(
                client=client,
                contents=[uploaded, prompt_text],
                schema_cls=LessonPayload,
                mode=mode,
            )
        except Exception as err:  # noqa: BLE001
            print(f"ERROR: Failed to generate '{item.id}': {err}")
            failed_ids.append(item.id)
            continue
        finally:
            if uploaded is not None:
                delete_uploaded_file(client, uploaded)
            if temp_slice is not None:
                temp_slice.unlink(missing_ok=True)

        payload = lesson.model_dump()
        resolved_kind, stats, errors, warnings = validate_data(
            payload,
            kind="lesson",
            raw_dir=paths["raw"],
        )
        check_lesson_constraints(lesson, item, allowed_pdfs, errors)

        if errors or (strict and warnings):
            repair_prompt = build_repair_prompt(
                expected_kind="lesson",
                expected_lesson_id=item.id,
                errors=errors,
                warnings=warnings,
                raw_output=json.dumps(payload, ensure_ascii=False, indent=2),
            )
            if repair_prompt is not None:
                print(
                    f"[REPAIR] '{item.id}' had {len(errors)} errors and {len(warnings)} warnings; "
                    "running 1 repair attempt..."
                )
                try:
                    repaired, used_model = generate_structured(
                        client=client,
                        contents=[repair_prompt],
                        schema_cls=LessonPayload,
                        mode=mode,
                    )
                    lesson = repaired
                    payload = lesson.model_dump()
                    resolved_kind, stats, errors, warnings = validate_data(
                        payload,
                        kind="lesson",
                        raw_dir=paths["raw"],
                    )
                    check_lesson_constraints(lesson, item, allowed_pdfs, errors)
                except Exception as err:  # noqa: BLE001
                    errors.append(f"Repair attempt failed: {err}")

        print_report(f"{item.id} ({used_model})", resolved_kind, stats, errors, warnings)

        if errors or (strict and warnings):
            print(f"[FAIL] Skipping cache save for '{item.id}'.")
            failed_ids.append(item.id)
            continue

        cache_path = paths["lesson_cache"] / f"{item.id}.json"
        cache_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        saved_count += 1
        print(f"Saved: {cache_path}")

    print(
        f"\n=== EXPAND SUMMARY ===\n"
        f"Saved: {saved_count} | Cached skipped: {skipped} | Failed: {len(failed_ids)}"
    )
    if failed_ids:
        print(f"Failed lessons: {', '.join(failed_ids)}")
        return 1

    print(
        "\nNext step:\n"
        f"  uv run clutched pack --course {course_id}"
    )
    return 0