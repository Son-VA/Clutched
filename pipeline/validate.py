import argparse
import json
import sys
from pathlib import Path
from pydantic import ValidationError

from schema import (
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
    cleaned: list[str] = []
    idx = 0
    length = len(text)
    while idx < length:
        if text[idx] == "\\":
            idx += 2
            continue
        cleaned.append(text[idx])
        idx += 1
    plain = "".join(cleaned)
    if plain.count(BLOCK_MATH) % 2 != 0:
        return False
    return plain.replace(BLOCK_MATH, "").count(INLINE_MATH) % 2 == 0


def check_markdown_math(text: str | None, location: str, warnings: list[str]) -> None:
    if text and not check_dollar_balanced(text):
        warnings.append(
            f"{location}: Số dấu '{INLINE_MATH}' hoặc '{BLOCK_MATH}' không cân bằng (dễ vỡ hiển thị KaTeX)."
        )


def check_unique_ids(items: list, label: str, errors: list[str]) -> set[str]:
    seen: set[str] = set()
    for item in items:
        item_id = getattr(item, "id", "").strip()
        if not item_id:
            errors.append(f"{label}: Có phần tử bị để trống trường 'id'.")
            continue
        if item_id in seen:
            errors.append(f"{label}: Trùng mã id '{item_id}'.")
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
        warnings.append(f"Không tìm thấy file PDF gốc để đối chiếu số trang: {pdf_path}")
        cache[file_id] = None
        return None
    try:
        import pymupdf
        with pymupdf.open(pdf_path) as doc:
            page_count = doc.page_count
        cache[file_id] = page_count
        return page_count
    except Exception as err:
        warnings.append(f"Không đọc được file PDF '{file_id}': {err}")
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
                f"{location}: Trích dẫn file '{ref.file_id}' không nằm trong danh sách pdf_files."
            )
        if raw_dir is not None:
            total = get_pdf_page_count(ref.file_id, raw_dir, page_cache, warnings)
            if total is not None:
                out_of_range = [p for p in ref.pages if p > total]
                if out_of_range:
                    errors.append(
                        f"{location}: Số trang {out_of_range} vượt quá tổng {total} trang của '{ref.file_id}'."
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
        loc = f"Công thức '{formula.id}'"
        if expected_lesson_id is not None and formula.lesson_id != expected_lesson_id:
            errors.append(
                f"{loc}: lesson_id là '{formula.lesson_id}' nhưng đang nằm trong bài '{expected_lesson_id}'."
            )
        raw_latex = formula.latex.strip()
        if not raw_latex:
            warnings.append(f"{loc}: Trường 'latex' đang bị rỗng.")
        else:
            if raw_latex.startswith(INLINE_MATH) or raw_latex.endswith(INLINE_MATH):
                warnings.append(
                    f"{loc}: Trường 'latex' bị bọc thừa dấu '{INLINE_MATH}' hoặc '{BLOCK_MATH}' (KaTeX cần chuỗi LaTeX thuần)."
                )
            if not check_braces_balanced(raw_latex):
                warnings.append(f"{loc}: Ngoặc nhọn '{{' và '}}' trong 'latex' không cân bằng.")
        check_markdown_math(formula.variables_md, f"{loc} (variables_md)", warnings)
        check_markdown_math(formula.when_to_use, f"{loc} (when_to_use)", warnings)
        validate_source_refs(formula.source_refs, loc, allowed_pdfs, raw_dir, page_cache, errors, warnings)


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
        loc = f"Thuật ngữ '{item.id}'"
        if expected_lesson_id is not None and item.lesson_id != expected_lesson_id:
            errors.append(
                f"{loc}: lesson_id là '{item.lesson_id}' nhưng đang nằm trong bài '{expected_lesson_id}'."
            )
        if not item.term_en.strip() or not item.term_vi.strip():
            warnings.append(f"{loc}: Nên điền đủ cả term_en và term_vi.")
        if not item.definition.strip():
            warnings.append(f"{loc}: Định nghĩa đang bị rỗng.")
        validate_source_refs(item.source_refs, loc, allowed_pdfs, raw_dir, page_cache, errors, warnings)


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
        loc = f"Câu hỏi '{question.id}'"
        if expected_lesson_id is not None and question.lesson_id != expected_lesson_id:
            errors.append(
                f"{loc}: lesson_id là '{question.lesson_id}' nhưng đang nằm trong bài '{expected_lesson_id}'."
            )
        check_markdown_math(question.prompt_md, f"{loc} (prompt_md)", warnings)
        check_markdown_math(question.answer_md, f"{loc} (answer_md)", warnings)
        check_markdown_math(question.solution_steps_md, f"{loc} (solution_steps_md)", warnings)
        if not question.answer_md.strip():
            warnings.append(f"{loc}: Thiếu đáp án ngắn trong 'answer_md'.")
        if not question.solution_steps_md.strip():
            warnings.append(f"{loc}: Thiếu lời giải trong 'solution_steps_md'.")
        if question.kind == "mcq":
            normalized = [opt.strip().lower() for opt in question.options]
            if any(not opt for opt in normalized):
                warnings.append(f"{loc}: Có lựa chọn trắc nghiệm bị rỗng.")
            if len(set(normalized)) < len(normalized):
                warnings.append(f"{loc}: Có các lựa chọn trắc nghiệm bị trùng nhau.")
            for idx, opt in enumerate(question.options, start=1):
                check_markdown_math(opt, f"{loc} (options[{idx}])", warnings)
        elif question.options:
            warnings.append(f"{loc}: Câu 'calculation' nên để mảng 'options' rỗng [].")
        validate_source_refs(question.source_refs, loc, allowed_pdfs, raw_dir, page_cache, errors, warnings)


def validate_lesson(
    lesson: LessonPayload,
    allowed_pdfs: set[str] | None,
    raw_dir: Path | None,
    page_cache: dict[str, int | None],
    errors: list[str],
    warnings: list[str],
) -> None:
    loc = f"Bài học '{lesson.id}'"
    if not lesson.blocks:
        warnings.append(f"{loc}: Chưa có mục kiến thức nào trong 'blocks'.")
    if not lesson.questions:
        warnings.append(f"{loc}: Chưa có câu hỏi nào trong 'questions'.")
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
    if any(key in data for key in ("blocks", "questions", "formulas")):
        return "lesson"
    raise ValueError(
        "Không tự nhận diện được loại file. Hãy truyền thêm --kind course, --kind lesson hoặc --kind skeleton."
    )


def load_json_file(file_path: Path) -> dict:
    raw = file_path.read_text(encoding="utf-8-sig").strip()
    if raw.startswith(CODE_FENCE):
        raise ValueError(
            f"File JSON đang dính dấu markdown code fence ({CODE_FENCE}json ... {CODE_FENCE}). Hãy xóa hai dòng đầu/cuối trước khi kiểm tra."
        )
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("Gốc của file JSON phải là một đối tượng {...}.")
    return data


def validate_file(
    file_path: Path,
    kind: str = "auto",
    raw_dir: Path | None = None,
) -> tuple[str, dict[str, int], list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    stats: dict[str, int] = {}
    page_cache: dict[str, int | None] = {}

    if not file_path.exists():
        return kind, stats, [f"Không tìm thấy file: {file_path}"], warnings

    try:
        data = load_json_file(file_path)
    except json.JSONDecodeError as err:
        return kind, stats, [f"Lỗi cú pháp JSON tại dòng {err.lineno}, cột {err.colno}: {err.msg}"], warnings
    except ValueError as err:
        return kind, stats, [str(err)], warnings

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
                warnings.append("Danh sách pdf_files có tên file bị trùng.")
            allowed_pdfs = set(course.pdf_files)
            lesson_ids = check_unique_ids(course.lessons, "Danh sách lessons", errors)
            orders = [lesson.order for lesson in course.lessons]
            if len(set(orders)) < len(orders):
                warnings.append("Có bài học bị trùng số thứ tự 'order'.")

            all_formulas = [f for lesson in course.lessons for f in lesson.formulas]
            all_glossary = [g for lesson in course.lessons for g in lesson.glossary]
            all_questions = [q for lesson in course.lessons for q in lesson.questions]
            check_unique_ids(all_formulas, "Toàn khóa formulas", errors)
            check_unique_ids(all_glossary, "Toàn khóa glossary", errors)
            check_unique_ids(all_questions, "Toàn khóa questions", errors)

            for lesson in course.lessons:
                validate_lesson(lesson, allowed_pdfs, raw_dir, page_cache, errors, warnings)

            for idx, conn in enumerate(course.connections, start=1):
                if conn.from_lesson_id not in lesson_ids:
                    errors.append(
                        f"Liên kết {idx}: from_lesson_id '{conn.from_lesson_id}' không tồn tại."
                    )
                if conn.to_lesson_id not in lesson_ids:
                    errors.append(
                        f"Liên kết {idx}: to_lesson_id '{conn.to_lesson_id}' không tồn tại."
                    )
                if conn.from_lesson_id == conn.to_lesson_id:
                    warnings.append(
                        f"Liên kết {idx}: Bài học '{conn.from_lesson_id}' đang tự nối tới chính nó."
                    )

            stats = {
                "bài học": len(course.lessons),
                "mục kiến thức": sum(len(lesson.blocks) for lesson in course.lessons),
                "công thức": len(all_formulas),
                "thuật ngữ": len(all_glossary),
                "câu hỏi": len(all_questions),
                "liên kết": len(course.connections),
            }

        elif resolved_kind == "lesson":
            lesson = LessonPayload.model_validate(data)
            check_unique_ids(lesson.formulas, f"Bài '{lesson.id}' formulas", errors)
            check_unique_ids(lesson.glossary, f"Bài '{lesson.id}' glossary", errors)
            check_unique_ids(lesson.questions, f"Bài '{lesson.id}' questions", errors)
            validate_lesson(lesson, None, raw_dir, page_cache, errors, warnings)
            stats = {
                "mục kiến thức": len(lesson.blocks),
                "công thức": len(lesson.formulas),
                "thuật ngữ": len(lesson.glossary),
                "câu hỏi": len(lesson.questions),
            }

        elif resolved_kind == "skeleton":
            skeleton = CourseSkeleton.model_validate(data)
            if len(set(skeleton.pdf_files)) < len(skeleton.pdf_files):
                warnings.append("Danh sách pdf_files có tên file bị trùng.")
            allowed_pdfs = set(skeleton.pdf_files)
            check_unique_ids(skeleton.lessons, "Danh sách lessons", errors)
            orders = [lesson.order for lesson in skeleton.lessons]
            if len(set(orders)) < len(orders):
                warnings.append("Có bài học trong đề cương bị trùng số thứ tự 'order'.")
            for lesson in skeleton.lessons:
                loc = f"Đề cương '{lesson.id}'"
                if lesson.pdf_file not in allowed_pdfs:
                    errors.append(
                        f"{loc}: pdf_file '{lesson.pdf_file}' không nằm trong danh sách pdf_files."
                    )
                if raw_dir is not None:
                    total = get_pdf_page_count(lesson.pdf_file, raw_dir, page_cache, warnings)
                    if total is not None and lesson.page_end > total:
                        errors.append(
                            f"{loc}: Khoảng trang {lesson.page_start}-{lesson.page_end} vượt quá tổng {total} trang của '{lesson.pdf_file}'."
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
                "file PDF": len(skeleton.pdf_files),
                "bài học": len(skeleton.lessons),
            }
        else:
            errors.append(f"Loại kiểm tra không hợp lệ: {resolved_kind}")

    except ValidationError as err:
        for item in err.errors():
            field_path = ".".join(str(part) for part in item["loc"])
            errors.append(f"Lỗi schema tại '{field_path}': {item['msg']}")

    return resolved_kind, stats, errors, warnings


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Kiểm tra định dạng, toàn vẹn liên kết và an toàn hiển thị cho file JSON của Clutched."
    )
    parser.add_argument("file", type=Path, help="Đường dẫn tới file JSON cần kiểm tra")
    parser.add_argument(
        "--kind",
        choices=["auto", "course", "lesson", "skeleton"],
        default="auto",
        help="Loại dữ liệu cần kiểm tra (mặc định: tự nhận diện)",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=None,
        help="Thư mục raw/ chứa PDF gốc để đối chiếu số trang thực tế",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Trả về mã lỗi khác 0 nếu có cả cảnh báo mềm",
    )
    args = parser.parse_args()

    resolved_kind, stats, errors, warnings = validate_file(
        file_path=args.file,
        kind=args.kind,
        raw_dir=args.raw_dir,
    )

    print(f"File: {args.file}")
    print(f"Loại: {resolved_kind}")
    if stats:
        summary = ", ".join(f"{value} {key}" for key, value in stats.items())
        print(f"Thống kê: {summary}")

    if errors:
        print(f"\n[LỖI CỨNG] ({len(errors)}) — cần sửa trước khi nạp vào web:")
        for err in errors:
            print(f"  - {err}")

    if warnings:
        print(f"\n[CẢNH BÁO] ({len(warnings)}) — nên rà soát lại:")
        for warn in warnings:
            print(f"  - {warn}")

    if not errors and not warnings:
        print("\nOK! File hoàn toàn hợp lệ, không có lỗi hay cảnh báo.")
    elif not errors:
        print("\nĐẠT! Không có lỗi cứng (vẫn nên xem qua các cảnh báo ở trên).")

    if errors or (args.strict and warnings):
        sys.exit(1)


if __name__ == "__main__":
    main()