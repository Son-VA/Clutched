import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = ROOT_DIR / ".env"
SPEC_DIR = ROOT_DIR / "spec"
PROMPTS_DIR = SPEC_DIR / "prompts"
COURSES_DIR = ROOT_DIR / "courses"
WEB_COURSES_DIR = ROOT_DIR / "web" / "public" / "courses"

load_dotenv(dotenv_path=ENV_PATH)


@dataclass(frozen=True)
class Settings:
    gemini_api_key: str
    model_fast: str
    model_deep: str
    model_fallbacks: tuple[str, ...]
    request_delay_sec: float
    default_lang: str


def get_settings() -> Settings:
    raw_fallbacks = os.getenv("GEMINI_MODEL_FALLBACKS", "")
    fallbacks = tuple(item.strip() for item in raw_fallbacks.split(",") if item.strip())
    raw_delay = os.getenv("GEMINI_REQUEST_DELAY_SEC", "15").strip()
    try:
        delay_sec = max(0.0, float(raw_delay))
    except ValueError:
        delay_sec = 15.0
    env_lang = os.getenv("CLUTCHED_DEFAULT_LANG", "vi").strip().lower()
    default_lang = "en" if env_lang == "en" else "vi"
    return Settings(
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        model_fast=os.getenv("GEMINI_MODEL_FAST", "gemini-3.5-flash-lite").strip(),
        model_deep=os.getenv("GEMINI_MODEL_DEEP", "gemini-3.6-flash").strip(),
        model_fallbacks=fallbacks,
        request_delay_sec=delay_sec,
        default_lang=default_lang,
    )


def has_valid_gemini_key(settings: Settings) -> bool:
    return bool(settings.gemini_api_key) and settings.gemini_api_key != "your_api_key_here"


def require_gemini_key(settings: Settings) -> str:
    if not has_valid_gemini_key(settings):
        raise RuntimeError(
            "GEMINI_API_KEY is missing or still set to a placeholder in .env. "
            "You can still use the no-key web chat workflow via 'clutched prompt' and 'clutched import'."
        )
    return settings.gemini_api_key


def get_course_paths(course_id: str) -> dict[str, Path]:
    slug = course_id.strip()
    course_dir = COURSES_DIR / slug
    web_course_dir = WEB_COURSES_DIR / slug
    return {
        "root": course_dir,
        "raw": course_dir / "raw",
        "outbox": course_dir / "outbox",
        "cache": course_dir / "cache",
        "lesson_cache": course_dir / "cache" / "lessons",
        "skeleton_cache": course_dir / "cache" / "skeleton_chunks",
        "connections_cache": course_dir / "cache" / "connections.json",
        "skeleton": course_dir / "skeleton.json",
        "course": course_dir / "course.json",
        "web_root": web_course_dir,
        "web_pdfs": web_course_dir / "pdfs",
        "web_course": web_course_dir / "course.json",
    }