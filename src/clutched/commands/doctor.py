import time
from google import genai

from clutched.config import ENV_PATH, SPEC_DIR, get_settings, has_valid_gemini_key


GENERATED_SPEC_FILES = (
    "course.schema.json",
    "lesson.schema.json",
    "sample_course.json",
    "sample_lesson.json",
)
MANUAL_SPEC_FILES = (
    "README.md",
    "prompts/generate_lesson.md",
    "prompts/repair_json.md",
    "prompts/build_skeleton.md",
    "prompts/build_connections.md",
)
EXPECTED_SPEC_FILES = GENERATED_SPEC_FILES + MANUAL_SPEC_FILES


def classify_probe_error(err: Exception) -> tuple[str, str]:
    msg = str(err).replace("\n", " ")
    if "503" in msg:
        return "[503]", "Temporarily overloaded"
    if "429" in msg:
        return "[429]", "Rate limit / free-tier quota exceeded"
    if "404" in msg:
        return "[404]", "Unavailable for generateContent"
    if "403" in msg:
        return "[403]", "Permission denied"
    if "401" in msg:
        return "[401]", "Invalid API key"
    return "[ERR]", msg[:140]


def probe_model(client: genai.Client, model_name: str) -> bool:
    start = time.perf_counter()
    try:
        resp = client.models.generate_content(
            model=model_name,
            contents="Reply with OK only.",
        )
        elapsed = time.perf_counter() - start
        reply = (resp.text or "").strip()
        meta = getattr(resp, "usage_metadata", None)
        thoughts = getattr(meta, "thoughts_token_count", None)
        out_tokens = getattr(meta, "candidates_token_count", None)
        print(
            f"[OK]  {model_name:<24} | {elapsed:6.2f}s | "
            f"out={out_tokens} | thinking={thoughts} | reply={reply!r}"
        )
        return True
    except Exception as err:  # noqa: BLE001
        elapsed = time.perf_counter() - start
        tag, reason = classify_probe_error(err)
        print(f"{tag:<5} {model_name:<24} | {elapsed:6.2f}s | {reason}")
        return False


def run_doctor(list_models: bool = False, probe_all: bool = False) -> int:
    settings = get_settings()
    print("=== CLUTCHED ENVIRONMENT CHECK ===")
    print(f".env file: {'Found' if ENV_PATH.exists() else 'Missing'}")

    missing_generated = [
        name for name in GENERATED_SPEC_FILES if not (SPEC_DIR / name).exists()
    ]
    missing_manual = [
        name for name in MANUAL_SPEC_FILES if not (SPEC_DIR / name).exists()
    ]
    if not missing_generated and not missing_manual:
        print(f"spec/ directory: All {len(EXPECTED_SPEC_FILES)} required files present")
    else:
        if missing_generated:
            print(
                f"spec/ generated files missing: {missing_generated} "
                "(run: uv run clutched spec)"
            )
        if missing_manual:
            print(
                f"spec/ manual files missing: {missing_manual} "
                "(restore from git or templates)"
            )

    print(f"Default language: {settings.default_lang}")
    print(f"Fast model: {settings.model_fast}")
    print(f"Deep model: {settings.model_deep}")
    print(
        f"Fallback models: {', '.join(settings.model_fallbacks) if settings.model_fallbacks else '(none)'}"
    )

    if not has_valid_gemini_key(settings):
        print(
            "\nNo valid GEMINI_API_KEY configured in .env.\n"
            "The web chat workflow (prompt/import) works without a key; add a key to use Gemini API automation."
        )
        return 0 if not (list_models or probe_all) else 1

    print(f"\nLoaded GEMINI_API_KEY (length: {len(settings.gemini_api_key)} chars)")
    client = genai.Client(api_key=settings.gemini_api_key)

    if list_models:
        print("\n=== AVAILABLE GEMINI MODELS ===")
        for model in client.models.list():
            name = getattr(model, "name", "") or ""
            if "gemini" in name.lower():
                display = getattr(model, "display_name", "")
                print(f"- {name}" + (f" ({display})" if display else ""))

    targets: list[str] = []
    candidates = (
        [settings.model_fast, settings.model_deep, *settings.model_fallbacks]
        if probe_all
        else [settings.model_fast, settings.model_deep]
    )
    for name in candidates:
        if name and name not in targets:
            targets.append(name)

    print("\n=== MODEL CONNECTIVITY CHECK ===")
    ok_count = 0
    for idx, model_name in enumerate(targets):
        if probe_model(client, model_name):
            ok_count += 1
        if idx < len(targets) - 1:
            time.sleep(2)

    if ok_count == 0:
        print("\nNo models responded with OK.")
        return 1

    print(f"\nDone: {ok_count}/{len(targets)} models active.")
    return 0