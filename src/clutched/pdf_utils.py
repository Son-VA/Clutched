import re
import unicodedata
from pathlib import Path
import pymupdf


def to_slug(text: str, max_len: int = 28) -> str:
    replaced = text.replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", replaced)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower()
    slug = re.sub(r"[^a-z0-9]+", "-", ascii_text).strip("-")
    return slug[:max_len].strip("-") or "lesson"


def default_course_title(course_id: str) -> str:
    words = [part for part in re.split(r"[-_\s]+", course_id.strip()) if part]
    return " ".join(word.capitalize() for word in words) or course_id


def list_pdf_files(raw_dir: Path) -> list[Path]:
    if not raw_dir.exists():
        return []
    return sorted(
        [
            item
            for item in raw_dir.iterdir()
            if item.is_file() and item.suffix.lower() == ".pdf"
        ],
        key=lambda item: item.name.lower(),
    )


def get_pdf_page_count(pdf_path: Path) -> int:
    with pymupdf.open(pdf_path) as doc:
        return doc.page_count


def build_chunk_ranges(total_pages: int, chunk_pages: int) -> list[tuple[int, int]]:
    ranges: list[tuple[int, int]] = []
    start = 1
    while start <= total_pages:
        end = min(start + chunk_pages - 1, total_pages)
        ranges.append((start, end))
        start = end + 1
    return ranges


def parse_page_range(spec: str, total_pages: int) -> tuple[int, int]:
    cleaned = spec.strip().lower()
    if not cleaned or cleaned == "all":
        return 1, total_pages
    match = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", cleaned)
    if not match:
        raise ValueError(
            f"Invalid page range '{spec}'. Use formats like '1-15', '5', or 'all'."
        )
    start = int(match.group(1))
    end = int(match.group(2)) if match.group(2) else start
    if start < 1 or end < start or end > total_pages:
        raise ValueError(
            f"Page range {start}-{end} is out of bounds for document (1-{total_pages})."
        )
    return start, end


def write_pdf_slice(src_path: Path, start_page: int, end_page: int, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with pymupdf.open(src_path) as src_doc, pymupdf.open() as slice_doc:
        slice_doc.insert_pdf(src_doc, from_page=start_page - 1, to_page=end_page - 1)
        slice_doc.save(out_path)