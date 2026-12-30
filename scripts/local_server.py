from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import sys
import tempfile
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import unquote

HOST = "127.0.0.1"
PORT = 8765
MAX_REQUEST_BYTES = 250 * 1024 * 1024  # 250 MB
MIN_TEXT_CHARS_PER_PAGE = 40
MAX_PREVIEW_PAGES_PER_BLOCK = 4
MAX_PREVIEW_CHARS_PER_BLOCK = 3500

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLIC_COURSES_DIR = REPO_ROOT / "web" / "public" / "courses"
COURSES_WORK_DIR = REPO_ROOT / "courses"

COURSE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,80}$")
BAD_SEG_CHARS_RE = re.compile(r'[<>:"|?*\x00-\x1f]')
CONTROL_LATEX_RE = re.compile(r"[\x08\x0b\x0c]")


def safe_console_utf8() -> None:
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    if hasattr(sys.stderr, "reconfigure"):
        try:
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass


def detect_capabilities() -> dict[str, Any]:
    has_fitz = False
    has_pypdf = False
    has_pytesseract = False
    has_pil = False
    tesseract_bin = shutil.which("tesseract")
    tesseract_langs: list[str] = []

    try:
        import fitz  # noqa: F401

        has_fitz = True
    except ImportError:
        pass

    try:
        import pypdf  # noqa: F401

        has_pypdf = True
    except ImportError:
        pass

    try:
        from PIL import Image  # noqa: F401

        has_pil = True
    except ImportError:
        pass

    try:
        import pytesseract

        has_pytesseract = True
        if tesseract_bin:
            try:
                tesseract_langs = list(pytesseract.get_languages(config=""))
            except Exception:
                tesseract_langs = []
    except ImportError:
        pass

    pdf_engine = "pymupdf" if has_fitz else ("pypdf" if has_pypdf else "none")
    ocr_ready = bool(has_fitz and has_pil and has_pytesseract and tesseract_bin)

    return {
        "pdf_engine": pdf_engine,
        "pymupdf": has_fitz,
        "pypdf": has_pypdf,
        "ocr_ready": ocr_ready,
        "pytesseract": has_pytesseract,
        "pillow": has_pil,
        "tesseract_bin": bool(tesseract_bin),
        "tesseract_langs": tesseract_langs,
    }


def write_json_atomic(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), suffix=".tmp", prefix=".clutched_")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=4)
            handle.write("\n")
        os.replace(str(tmp_path), str(path))
    except Exception:
        if tmp_path.exists():
            tmp_path.unlink(missing_ok=True)
        raise


def read_json_file(path: Path, default: Any) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def validate_course_id(course_id: str) -> str:
    cleaned = course_id.strip().lower()
    if not COURSE_ID_RE.match(cleaned):
        raise ValueError(
            "Course ID chỉ gồm chữ thường không dấu (a-z), số (0-9), dấu gạch ngang (-) hoặc gạch dưới (_)."
        )
    return cleaned


def resolve_course_dir(root: Path, course_id: str) -> Path:
    base = root.resolve()
    target = (base / course_id).resolve()
    if target.parent != base:
        raise ValueError("Course ID không hợp lệ.")
    return target


def normalize_pdf_relpath(raw_path: str) -> str:
    text = unicodedata.normalize("NFC", raw_path or "").replace("\\", "/").strip()
    text = text.strip("/")
    if not text:
        raise ValueError("Tên file PDF bị rỗng.")

    raw_segments = text.split("/")
    clean_segments: list[str] = []
    for seg in raw_segments:
        if seg in ("", "."):
            continue
        if seg == "..":
            raise ValueError(f"Đường dẫn không hợp lệ: {raw_path}")
        sanitized = BAD_SEG_CHARS_RE.sub("_", seg).strip(" .")
        if not sanitized:
            sanitized = "file"
        clean_segments.append(sanitized)

    if not clean_segments:
        raise ValueError(f"Tên file PDF không hợp lệ: {raw_path}")

    rel = "/".join(clean_segments)
    if not rel.lower().endswith(".pdf"):
        raise ValueError(f"Bỏ qua file không phải PDF: {raw_path}")
    return rel


def is_valid_pdf_bytes(data: bytes) -> bool:
    return b"%PDF-" in data[:1024]


def list_pdf_files(pdfs_dir: Path) -> list[str]:
    if not pdfs_dir.exists():
        return []
    found: list[str] = []
    for item in sorted(pdfs_dir.rglob("*")):
        if item.is_file() and item.suffix.lower() == ".pdf":
            rel = unicodedata.normalize("NFC", item.relative_to(pdfs_dir).as_posix())
            found.append(rel)
    return found


def pick_ocr_lang(langs: list[str]) -> str:
    if "vie" in langs and "eng" in langs:
        return "vie+eng"
    if "vie" in langs:
        return "vie"
    if "eng" in langs:
        return "eng"
    return langs[0] if langs else "eng"


def extract_pdf_pages(pdf_path: Path, caps: dict[str, Any]) -> dict[str, Any]:
    pages_out: list[dict[str, Any]] = []
    warnings: list[str] = []
    engine = caps["pdf_engine"]

    if engine == "pymupdf":
        import fitz

        ocr_ready = caps["ocr_ready"]
        ocr_lang = pick_ocr_lang(caps["tesseract_langs"])
        pytesseract = None
        image_mod = None
        if ocr_ready:
            import pytesseract as _pt
            from PIL import Image as _img

            pytesseract = _pt
            image_mod = _img

        with fitz.open(str(pdf_path)) as doc:
            for page_idx, page in enumerate(doc, start=1):
                raw_text = (page.get_text("text") or "").strip()
                if len(raw_text) >= MIN_TEXT_CHARS_PER_PAGE:
                    pages_out.append({"page": page_idx, "mode": "text", "text": raw_text})
                    continue

                if ocr_ready and pytesseract is not None and image_mod is not None:
                    try:
                        pix = page.get_pixmap(matrix=fitz.Matrix(200 / 72, 200 / 72))
                        img_mode = "RGBA" if pix.alpha else "RGB"
                        img = image_mod.frombytes(img_mode, [pix.width, pix.height], pix.samples)
                        ocr_text = (pytesseract.image_to_string(img, lang=ocr_lang) or "").strip()
                        if ocr_text:
                            pages_out.append({"page": page_idx, "mode": "ocr", "text": ocr_text})
                        else:
                            pages_out.append({"page": page_idx, "mode": "empty_scan", "text": ""})
                    except Exception as exc:
                        pages_out.append({"page": page_idx, "mode": "needs_ocr", "text": raw_text})
                        warnings.append(f"Trang {page_idx}: lỗi OCR ({exc}).")
                else:
                    pages_out.append({"page": page_idx, "mode": "needs_ocr", "text": raw_text})

    elif engine == "pypdf":
        from pypdf import PdfReader

        reader = PdfReader(str(pdf_path))
        for page_idx, page in enumerate(reader.pages, start=1):
            raw_text = (page.extract_text() or "").strip()
            mode = "text" if len(raw_text) >= MIN_TEXT_CHARS_PER_PAGE else "needs_ocr"
            pages_out.append({"page": page_idx, "mode": mode, "text": raw_text})
    else:
        warnings.append(
            "Chưa có pymupdf hoặc pypdf nên file PDF đã được lưu nhưng chưa trích xuất text. Cài nhanh: uv add pymupdf"
        )

    text_pages = sum(1 for p in pages_out if p["mode"] == "text")
    ocr_pages = sum(1 for p in pages_out if p["mode"] == "ocr")
    needs_ocr_pages = sum(1 for p in pages_out if p["mode"] in ("needs_ocr", "empty_scan"))

    if needs_ocr_pages > 0 and not caps["ocr_ready"]:
        warnings.append(
            f"Phát hiện {needs_ocr_pages} trang ít text/scan chưa OCR tự động (cần cài pymupdf + pillow + pytesseract + tesseract binary)."
        )

    return {
        "engine": engine,
        "page_count": len(pages_out),
        "text_pages": text_pages,
        "ocr_pages": ocr_pages,
        "needs_ocr_pages": needs_ocr_pages,
        "warnings": warnings,
        "pages": pages_out,
    }


def make_draft_lesson(file_id: str, extracted: dict[str, Any], order: int) -> dict[str, Any]:
    digest = hashlib.sha1(file_id.encode("utf-8")).hexdigest()[:8]
    lesson_id = f"pdf-{digest}"
    stem = Path(file_id).stem
    pages = extracted.get("pages", [])
    page_nums = [p["page"] for p in pages if isinstance(p.get("page"), int)]

    blocks: list[dict[str, Any]] = []
    if not pages:
        blocks.append(
            {
                "title": "PDF đã lưu (chưa trích xuất nội dung)",
                "origin": "from_slide",
                "intuition": "File gốc đã được gắn vào kho tài liệu của môn. Mở nguồn PDF bên dưới hoặc cài pymupdf để trích xuất text tự động.",
                "summary_md": (
                    f"Tệp `{file_id}` đã sẵn sàng ở mục **Source PDFs**. "
                    "Chạy `uv add pymupdf` rồi khởi động lại server nếu muốn tách text từng trang."
                ),
                "source_refs": [{"file_id": file_id, "pages": [1]}],
            }
        )
    else:
        for start in range(0, len(pages), MAX_PREVIEW_PAGES_PER_BLOCK):
            chunk = pages[start : start + MAX_PREVIEW_PAGES_PER_BLOCK]
            c_pages = [item["page"] for item in chunk]
            p_start, p_end = c_pages[0], c_pages[-1]
            sections: list[str] = []
            for item in chunk:
                page_no = item["page"]
                mode = item["mode"]
                text = (item.get("text") or "").strip()
                if mode == "needs_ocr":
                    note = "_[Trang scan/ảnh — chưa trích xuất text tự động; bấm link PDF bên dưới để xem trực tiếp.]_"
                    sections.append(f"**Trang {page_no}:** {text}\n\n{note}" if text else f"**Trang {page_no}:** {note}")
                elif mode == "empty_scan":
                    sections.append(f"**Trang {page_no}:** _[Trang ảnh trống hoặc OCR không nhận được chữ.]_")
                else:
                    tag = " _(OCR)_" if mode == "ocr" else ""
                    sections.append(f"**Trang {page_no}{tag}:**\n\n{text}")
            joined = "\n\n---\n\n".join(sections)
            if len(joined) > MAX_PREVIEW_CHARS_PER_BLOCK:
                joined = joined[:MAX_PREVIEW_CHARS_PER_BLOCK].rstrip() + "\n\n… _(Nội dung đầy đủ lưu trong thư mục `extracted/`.)_"
            label = f"Trang {p_start}" if p_start == p_end else f"Trang {p_start}–{p_end}"
            blocks.append(
                {
                    "title": label,
                    "origin": "from_slide",
                    "intuition": "Bản trích xuất nháp trực tiếp từ PDF gốc để kiểm tra link nguồn và đọc nhanh.",
                    "summary_md": joined,
                    "source_refs": [{"file_id": file_id, "pages": c_pages}],
                }
            )

    summary_parts = [f"{extracted['page_count']} trang"] if extracted["page_count"] > 0 else ["Đã lưu PDF"]
    if extracted["text_pages"] > 0:
        summary_parts.append(f"{extracted['text_pages']} trang text")
    if extracted["ocr_pages"] > 0:
        summary_parts.append(f"{extracted['ocr_pages']} trang OCR")
    if extracted["needs_ocr_pages"] > 0:
        summary_parts.append(f"{extracted['needs_ocr_pages']} trang cần OCR")

    return {
        "id": lesson_id,
        "order": order,
        "title": stem,
        "summary": f"Bài học nháp từ PDF ({', '.join(summary_parts)}). Thay thế bằng bản JSON đã biên soạn qua luồng Import JSON khi cần.",
        "exam_weight": "medium",
        "source_refs": [{"file_id": file_id, "pages": page_nums or [1]}],
        "blocks": blocks,
        "formulas": [],
        "glossary": [],
        "questions": [],
    }


def compute_features(course: dict[str, Any]) -> dict[str, bool]:
    lessons = course.get("lessons") or []
    has_formulas = any(bool(lesson.get("formulas")) for lesson in lessons)
    has_glossary = any(bool(lesson.get("glossary")) for lesson in lessons)
    has_calculations = any(
        q.get("kind") == "calculation"
        for lesson in lessons
        for q in (lesson.get("questions") or [])
    )
    has_connections = bool(course.get("connections"))
    return {
        "has_formulas": has_formulas,
        "has_glossary": has_glossary,
        "has_calculations": has_calculations,
        "has_connections": has_connections,
    }


def rebuild_course_manifest_entry(course: dict[str, Any]) -> dict[str, Any]:
    course_id = course["course_id"]
    lessons = course.get("lessons") or []
    formula_count = sum(len(lesson.get("formulas") or []) for lesson in lessons)
    glossary_count = sum(len(lesson.get("glossary") or []) for lesson in lessons)
    question_count = sum(len(lesson.get("questions") or []) for lesson in lessons)
    connection_count = len(course.get("connections") or [])
    pdf_files = course.get("pdf_files") or []
    features = compute_features(course)
    course["features"] = features
    return {
        "course_id": course_id,
        "title": course.get("title") or course_id,
        "subtitle": course.get("subtitle"),
        "language": course.get("language") or "vi",
        "lesson_count": len(lessons),
        "formula_count": formula_count,
        "glossary_count": glossary_count,
        "question_count": question_count,
        "connection_count": connection_count,
        "pdf_count": len(pdf_files),
        "features": features,
        "course_url": f"/courses/{course_id}/course.json",
        "pdf_base_url": f"/courses/{course_id}/pdfs",
    }


def update_manifest(entry: dict[str, Any]) -> None:
    manifest_path = PUBLIC_COURSES_DIR / "index.json"
    manifest = read_json_file(manifest_path, {"schema_version": "1.0", "courses": []})
    courses = manifest.get("courses")
    if not isinstance(courses, list):
        courses = []
    updated = [item for item in courses if item.get("course_id") != entry["course_id"]]
    updated.append(entry)
    updated.sort(key=lambda item: (item.get("title") or item.get("course_id") or "").lower())
    manifest["schema_version"] = "1.0"
    manifest["courses"] = updated
    write_json_atomic(manifest_path, manifest)


def parse_multipart(content_type: str, body: bytes) -> tuple[dict[str, list[str]], list[tuple[str, str, bytes]]]:
    match = re.search(r'boundary=(?:"([^"]+)"|([^;\s]+))', content_type, flags=re.IGNORECASE)
    if not match:
        raise ValueError("Thiếu boundary trong multipart/form-data.")
    boundary = (match.group(1) or match.group(2)).encode("ascii")
    delimiter = b"--" + boundary
    chunks = body.split(delimiter)

    fields: dict[str, list[str]] = {}
    files: list[tuple[str, str, bytes]] = []

    for chunk in chunks[1:]:
        if chunk.startswith(b"--"):
            break
        if chunk.startswith(b"\r\n"):
            chunk = chunk[2:]
        elif chunk.startswith(b"\n"):
            chunk = chunk[1:]

        sep_idx = chunk.find(b"\r\n\r\n")
        sep_len = 4
        if sep_idx == -1:
            sep_idx = chunk.find(b"\n\n")
            sep_len = 2
        if sep_idx == -1:
            continue

        raw_headers = chunk[:sep_idx]
        payload = chunk[sep_idx + sep_len :]
        if payload.endswith(b"\r\n"):
            payload = payload[:-2]
        elif payload.endswith(b"\n"):
            payload = payload[:-1]

        try:
            header_text = raw_headers.decode("utf-8")
        except UnicodeDecodeError:
            header_text = raw_headers.decode("latin-1")

        disposition = ""
        for line in header_text.splitlines():
            if line.lower().startswith("content-disposition:"):
                disposition = line
                break
        if not disposition:
            continue

        name_match = re.search(r'name="([^"]+)"', disposition)
        if not name_match:
            continue
        field_name = name_match.group(1)

        fn_star = re.search(r"filename\*\s*=\s*UTF-8''([^;\r\n]+)", disposition, flags=re.IGNORECASE)
        fn_plain = re.search(r'filename="((?:\\.|[^"\\])*)"', disposition)

        filename: str | None = None
        if fn_star:
            filename = unquote(fn_star.group(1).strip())
        elif fn_plain:
            filename = fn_plain.group(1).replace('\\"', '"').replace("\\\\", "\\")

        if filename is not None:
            files.append((field_name, filename, payload))
        else:
            value = payload.decode("utf-8", errors="replace")
            fields.setdefault(field_name, []).append(value)

    return fields, files


def validate_source_refs(refs: Any, path: str, errors: list[str], warnings: list[str], known_pdfs: set[str]) -> None:
    if refs is None:
        return
    if not isinstance(refs, list):
        errors.append(f"{path}: phải là mảng source_refs.")
        return
    for idx, ref in enumerate(refs):
        loc = f"{path}[{idx}]"
        if not isinstance(ref, dict):
            errors.append(f"{loc}: phải là object.")
            continue
        file_id = ref.get("file_id")
        if not isinstance(file_id, str) or not file_id.strip():
            errors.append(f"{loc}.file_id: phải là chuỗi không rỗng.")
        elif known_pdfs and unicodedata.normalize("NFC", file_id) not in known_pdfs:
            warnings.append(f"{loc}.file_id ('{file_id}') chưa có trong thư mục pdfs/ của môn này.")
        pages = ref.get("pages")
        if not isinstance(pages, list) or not pages:
            errors.append(f"{loc}.pages: phải là mảng số trang (>= 1).")
        else:
            for p_idx, page in enumerate(pages):
                if isinstance(page, bool) or not isinstance(page, int) or page < 1:
                    errors.append(f"{loc}.pages[{p_idx}]: số trang phải là số nguyên >= 1.")


def validate_lesson_obj(lesson: Any, path: str, errors: list[str], warnings: list[str], known_pdfs: set[str]) -> None:
    if not isinstance(lesson, dict):
        errors.append(f"{path}: phải là object bài học.")
        return

    for key in ("id", "title", "summary"):
        val = lesson.get(key)
        if not isinstance(val, str) or (key != "summary" and not val.strip()):
            errors.append(f"{path}.{key}: bắt buộc là chuỗi hợp lệ.")

    order = lesson.get("order")
    if isinstance(order, bool) or not isinstance(order, int) or order < 1:
        errors.append(f"{path}.order: bắt buộc là số nguyên >= 1.")

    if lesson.get("exam_weight") not in ("high", "medium", "low"):
        errors.append(f"{path}.exam_weight: chỉ nhận 'high', 'medium' hoặc 'low'.")

    validate_source_refs(lesson.get("source_refs"), f"{path}.source_refs", errors, warnings, known_pdfs)

    blocks = lesson.get("blocks") or []
    if not isinstance(blocks, list):
        errors.append(f"{path}.blocks: phải là mảng.")
    else:
        for i, block in enumerate(blocks):
            loc = f"{path}.blocks[{i}]"
            if not isinstance(block, dict):
                errors.append(f"{loc}: phải là object.")
                continue
            for key in ("title", "intuition", "summary_md"):
                if not isinstance(block.get(key), str):
                    errors.append(f"{loc}.{key}: bắt buộc là chuỗi.")
            if block.get("origin") not in ("from_slide", "ai_expanded"):
                errors.append(f"{loc}.origin: chỉ nhận 'from_slide' hoặc 'ai_expanded'.")
            if isinstance(block.get("summary_md"), str) and CONTROL_LATEX_RE.search(block["summary_md"]):
                warnings.append(f"{loc}.summary_md: có ký tự điều khiển lạ (thường do escape thiếu \\\\ trong LaTeX).")
            validate_source_refs(block.get("source_refs"), f"{loc}.source_refs", errors, warnings, known_pdfs)

    formulas = lesson.get("formulas") or []
    if not isinstance(formulas, list):
        errors.append(f"{path}.formulas: phải là mảng.")
    else:
        for i, formula in enumerate(formulas):
            loc = f"{path}.formulas[{i}]"
            if not isinstance(formula, dict):
                errors.append(f"{loc}: phải là object.")
                continue
            for key in ("id", "lesson_id", "name", "latex", "variables_md"):
                if not isinstance(formula.get(key), str):
                    errors.append(f"{loc}.{key}: bắt buộc là chuỗi.")
            if isinstance(formula.get("latex"), str) and CONTROL_LATEX_RE.search(formula["latex"]):
                warnings.append(f"{loc}.latex: có ký tự điều khiển lạ (kiểm tra escape \\\\).")
            validate_source_refs(formula.get("source_refs"), f"{loc}.source_refs", errors, warnings, known_pdfs)

    glossary = lesson.get("glossary") or []
    if not isinstance(glossary, list):
        errors.append(f"{path}.glossary: phải là mảng.")
    else:
        for i, term in enumerate(glossary):
            loc = f"{path}.glossary[{i}]"
            if not isinstance(term, dict):
                errors.append(f"{loc}: phải là object.")
                continue
            for key in ("id", "lesson_id", "term_en", "term_vi", "definition"):
                if not isinstance(term.get(key), str):
                    errors.append(f"{loc}.{key}: bắt buộc là chuỗi.")
            validate_source_refs(term.get("source_refs"), f"{loc}.source_refs", errors, warnings, known_pdfs)

    questions = lesson.get("questions") or []
    if not isinstance(questions, list):
        errors.append(f"{path}.questions: phải là mảng.")
    else:
        for i, q in enumerate(questions):
            loc = f"{path}.questions[{i}]"
            if not isinstance(q, dict):
                errors.append(f"{loc}: phải là object.")
                continue
            for key in ("id", "lesson_id", "prompt_md", "answer_md", "solution_steps_md"):
                if not isinstance(q.get(key), str):
                    errors.append(f"{loc}.{key}: bắt buộc là chuỗi.")
            kind = q.get("kind")
            if kind not in ("mcq", "calculation"):
                errors.append(f"{loc}.kind: chỉ nhận 'mcq' hoặc 'calculation'.")
            if q.get("difficulty") not in ("easy", "medium", "hard"):
                errors.append(f"{loc}.difficulty: chỉ nhận 'easy', 'medium' hoặc 'hard'.")
            if kind == "mcq":
                options = q.get("options")
                idx = q.get("correct_option_index")
                if not isinstance(options, list) or len(options) < 2:
                    errors.append(f"{loc}.options: câu MCQ cần ít nhất 2 lựa chọn.")
                elif isinstance(idx, bool) or not isinstance(idx, int) or idx < 0 or idx >= len(options):
                    errors.append(f"{loc}.correct_option_index: phải là số nguyên 0-based trong [0, {len(options) - 1}].")
            validate_source_refs(q.get("source_refs"), f"{loc}.source_refs", errors, warnings, known_pdfs)


class ClutchedHandler(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        print(f"[clutched-api] {self.address_string()} - {format % args}")

    def send_cors_headers(self) -> None:
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def send_json(self, status: int, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_cors_headers()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def read_body(self) -> bytes:
        length_str = self.headers.get("Content-Length", "0")
        try:
            length = int(length_str)
        except ValueError:
            raise ValueError("Content-Length không hợp lệ.")
        if length <= 0:
            return b""
        if length > MAX_REQUEST_BYTES:
            raise OverflowError("Dung lượng upload vượt quá giới hạn 250 MB.")
        return self.rfile.read(length)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_cors_headers()
        self.end_headers()

    def do_GET(self) -> None:
        path = self.path.split("?", 1)[0]
        if path == "/api/health":
            self.send_json(
                200,
                {
                    "ok": True,
                    "service": "clutched-local-server",
                    "capabilities": detect_capabilities(),
                },
            )
            return
        self.send_json(404, {"ok": False, "error": f"Không tìm thấy endpoint: {path}"})

    def do_POST(self) -> None:
        path = self.path.split("?", 1)[0]
        try:
            if path == "/api/upload-pdfs":
                self.handle_upload_pdfs()
                return
            if path == "/api/import-json":
                self.handle_import_json()
                return
            self.send_json(404, {"ok": False, "error": f"Không tìm thấy endpoint: {path}"})
        except OverflowError as exc:
            self.send_json(413, {"ok": False, "error": str(exc)})
        except ValueError as exc:
            self.send_json(400, {"ok": False, "error": str(exc)})
        except Exception as exc:
            self.send_json(500, {"ok": False, "error": f"Lỗi server nội bộ: {exc}"})

    def handle_upload_pdfs(self) -> None:
        content_type = self.headers.get("Content-Type", "")
        if "multipart/form-data" not in content_type.lower():
            raise ValueError("Request phải là multipart/form-data.")

        body = self.read_body()
        fields, files = parse_multipart(content_type, body)
        if not files:
            raise ValueError("Chưa có file PDF nào được gửi lên.")

        course_id = validate_course_id((fields.get("course_id") or [""])[0])
        title = (fields.get("title") or [""])[0].strip() or course_id
        lang = (fields.get("language") or ["vi"])[0].strip().lower()
        if lang not in ("vi", "en"):
            lang = "vi"
        create_drafts = (fields.get("create_draft_lessons") or ["true"])[0].lower() in ("true", "1", "yes")
        relpaths = fields.get("relpaths") or []

        public_dir = resolve_course_dir(PUBLIC_COURSES_DIR, course_id)
        pdfs_dir = public_dir / "pdfs"
        extracted_dir = resolve_course_dir(COURSES_WORK_DIR, course_id) / "extracted"
        pdfs_dir.mkdir(parents=True, exist_ok=True)
        extracted_dir.mkdir(parents=True, exist_ok=True)

        course_path = public_dir / "course.json"
        course = read_json_file(
            course_path,
            {
                "schema_version": "1.0",
                "course_id": course_id,
                "title": title,
                "subtitle": None,
                "language": lang,
                "features": {
                    "has_formulas": False,
                    "has_glossary": False,
                    "has_calculations": False,
                    "has_connections": False,
                },
                "pdf_files": [],
                "connections": [],
                "lessons": [],
            },
        )
        if not course.get("title") or course["title"] == course_id:
            course["title"] = title
        course["language"] = lang
        course["course_id"] = course_id
        course["schema_version"] = "1.0"

        caps = detect_capabilities()
        lessons: list[dict[str, Any]] = list(course.get("lessons") or [])
        max_order = max((int(item.get("order", 0)) for item in lessons), default=0)

        results: list[dict[str, Any]] = []
        skipped: list[str] = []

        for idx, (_field_name, orig_filename, payload) in enumerate(files):
            raw_rel = relpaths[idx] if idx < len(relpaths) and relpaths[idx].strip() else orig_filename
            try:
                rel_id = normalize_pdf_relpath(raw_rel)
            except ValueError as exc:
                skipped.append(str(exc))
                continue

            if not is_valid_pdf_bytes(payload):
                skipped.append(f"Bỏ qua '{rel_id}': nội dung không phải file PDF hợp lệ.")
                continue

            dest = (pdfs_dir / Path(*rel_id.split("/"))).resolve()
            if not str(dest).startswith(str(pdfs_dir.resolve())):
                skipped.append(f"Bỏ qua '{rel_id}': đường dẫn vượt khỏi thư mục môn.")
                continue

            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(payload)

            extracted = extract_pdf_pages(dest, caps)
            digest = hashlib.sha1(rel_id.encode("utf-8")).hexdigest()[:8]
            write_json_atomic(
                extracted_dir / f"{digest}.json",
                {
                    "file_id": rel_id,
                    "course_id": course_id,
                    "engine": extracted["engine"],
                    "page_count": extracted["page_count"],
                    "text_pages": extracted["text_pages"],
                    "ocr_pages": extracted["ocr_pages"],
                    "needs_ocr_pages": extracted["needs_ocr_pages"],
                    "pages": extracted["pages"],
                },
            )

            draft_status = "skipped"
            if create_drafts:
                draft_id = f"pdf-{digest}"
                existing_idx = next((i for i, item in enumerate(lessons) if item.get("id") == draft_id), None)
                if existing_idx is None:
                    max_order += 1
                    lessons.append(make_draft_lesson(rel_id, extracted, max_order))
                    draft_status = "created"
                else:
                    existing = lessons[existing_idx]
                    has_curated = bool(existing.get("formulas") or existing.get("questions") or existing.get("glossary"))
                    if not has_curated:
                        lessons[existing_idx] = make_draft_lesson(rel_id, extracted, int(existing.get("order", max_order)))
                        draft_status = "updated"
                    else:
                        draft_status = "preserved"

            results.append(
                {
                    "file_id": rel_id,
                    "size_bytes": len(payload),
                    "engine": extracted["engine"],
                    "page_count": extracted["page_count"],
                    "text_pages": extracted["text_pages"],
                    "ocr_pages": extracted["ocr_pages"],
                    "needs_ocr_pages": extracted["needs_ocr_pages"],
                    "draft_status": draft_status,
                    "warnings": extracted["warnings"],
                }
            )

        if not results:
            raise ValueError("; ".join(skipped) if skipped else "Không có file PDF hợp lệ nào để lưu.")

        course["lessons"] = lessons
        course["pdf_files"] = list_pdf_files(pdfs_dir)
        entry = rebuild_course_manifest_entry(course)
        write_json_atomic(course_path, course)
        update_manifest(entry)

        self.send_json(
            200,
            {
                "ok": True,
                "course_id": course_id,
                "capabilities": caps,
                "saved_files": results,
                "skipped": skipped,
                "manifest_entry": entry,
            },
        )

    def handle_import_json(self) -> None:
        raw = self.read_body()
        req = json.loads(raw.decode("utf-8"))
        if not isinstance(req, dict):
            raise ValueError("Body JSON phải là object.")

        course_id = validate_course_id(str(req.get("course_id") or ""))
        payload = req.get("payload")
        if not isinstance(payload, dict):
            raise ValueError("Thiếu object 'payload' hợp lệ.")

        public_dir = resolve_course_dir(PUBLIC_COURSES_DIR, course_id)
        pdfs_dir = public_dir / "pdfs"
        course_path = public_dir / "course.json"
        actual_pdfs = list_pdf_files(pdfs_dir)
        known_pdf_set = {unicodedata.normalize("NFC", item) for item in actual_pdfs}

        errors: list[str] = []
        warnings: list[str] = []

        is_course_pack = "lessons" in payload or "schema_version" in payload
        existing = read_json_file(course_path, None)

        if is_course_pack:
            lessons = payload.get("lessons") or []
            if not isinstance(lessons, list):
                errors.append("lessons: phải là mảng.")
            else:
                seen_ids: set[str] = set()
                for idx, lesson in enumerate(lessons):
                    validate_lesson_obj(lesson, f"lessons[{idx}]", errors, warnings, known_pdf_set)
                    lid = lesson.get("id") if isinstance(lesson, dict) else None
                    if isinstance(lid, str):
                        if lid in seen_ids:
                            errors.append(f"lessons[{idx}].id ('{lid}') bị trùng.")
                        seen_ids.add(lid)
            if payload.get("language") not in (None, "vi", "en"):
                errors.append("language: chỉ nhận 'vi' hoặc 'en'.")
            if errors:
                self.send_json(400, {"ok": False, "errors": errors, "warnings": warnings})
                return

            merged_title = str(req.get("title") or payload.get("title") or (existing or {}).get("title") or course_id).strip()
            merged_lang = str(req.get("language") or payload.get("language") or (existing or {}).get("language") or "vi").strip()
            if merged_lang not in ("vi", "en"):
                merged_lang = "vi"

            course = {
                "schema_version": "1.0",
                "course_id": course_id,
                "title": merged_title,
                "subtitle": req.get("subtitle", payload.get("subtitle")),
                "language": merged_lang,
                "features": payload.get("features") or {},
                "pdf_files": actual_pdfs or list(payload.get("pdf_files") or []),
                "connections": list(payload.get("connections") or []),
                "lessons": lessons,
            }
            mode = "course_pack"
        else:
            validate_lesson_obj(payload, "lesson", errors, warnings, known_pdf_set)
            if errors:
                self.send_json(400, {"ok": False, "errors": errors, "warnings": warnings})
                return

            base_title = str(req.get("title") or (existing or {}).get("title") or course_id).strip()
            base_lang = str(req.get("language") or (existing or {}).get("language") or "vi").strip()
            if base_lang not in ("vi", "en"):
                base_lang = "vi"

            course = existing or {
                "schema_version": "1.0",
                "course_id": course_id,
                "title": base_title,
                "subtitle": req.get("subtitle"),
                "language": base_lang,
                "features": {},
                "pdf_files": [],
                "connections": [],
                "lessons": [],
            }
            course["course_id"] = course_id
            course["schema_version"] = "1.0"
            if req.get("title"):
                course["title"] = base_title
            if req.get("language") in ("vi", "en"):
                course["language"] = base_lang

            lessons = list(course.get("lessons") or [])
            target_id = payload["id"]
            existing_idx = next((i for i, item in enumerate(lessons) if item.get("id") == target_id), None)
            if existing_idx is not None:
                lessons[existing_idx] = payload
                mode = "lesson_updated"
            else:
                lessons.append(payload)
                mode = "lesson_added"
            course["lessons"] = lessons
            course["pdf_files"] = actual_pdfs

        entry = rebuild_course_manifest_entry(course)
        write_json_atomic(course_path, course)
        update_manifest(entry)

        self.send_json(
            200,
            {
                "ok": True,
                "course_id": course_id,
                "mode": mode,
                "warnings": warnings,
                "manifest_entry": entry,
            },
        )


def main() -> None:
    safe_console_utf8()
    PUBLIC_COURSES_DIR.mkdir(parents=True, exist_ok=True)
    COURSES_WORK_DIR.mkdir(parents=True, exist_ok=True)
    caps = detect_capabilities()
    server = ThreadingHTTPServer((HOST, PORT), ClutchedHandler)
    print(f"Clutched local API running at http://{HOST}:{PORT}")
    print(f"PDF engine: {caps['pdf_engine']} | OCR ready: {caps['ocr_ready']}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()