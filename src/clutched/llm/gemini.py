import json
import time
from pathlib import Path
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

from clutched.config import get_settings, require_gemini_key

T = TypeVar("T", bound=BaseModel)


def build_model_chain(primary: str, fallbacks: tuple[str, ...] | list[str]) -> list[str]:
    chain: list[str] = []
    for name in [primary, *fallbacks]:
        if name and name not in chain:
            chain.append(name)
    return chain


def create_client() -> genai.Client:
    settings = get_settings()
    api_key = require_gemini_key(settings)
    return genai.Client(api_key=api_key)


def get_file_state(uploaded) -> str:
    state = getattr(uploaded, "state", None)
    if state is None:
        return ""
    return str(getattr(state, "name", state)).upper()


def upload_pdf(client: genai.Client, pdf_path: Path, timeout_sec: int = 120):
    with open(pdf_path, "rb") as file_obj:
        uploaded = client.files.upload(
            file=file_obj,
            config=types.UploadFileConfig(mime_type="application/pdf"),
        )
    deadline = time.monotonic() + timeout_sec
    while get_file_state(uploaded) == "PROCESSING":
        if time.monotonic() >= deadline:
            delete_uploaded_file(client, uploaded)
            raise RuntimeError(
                f"Timed out waiting for Gemini Files API to process '{pdf_path.name}'."
            )
        time.sleep(2)
        uploaded = client.files.get(name=uploaded.name)
    if get_file_state(uploaded) == "FAILED":
        raise RuntimeError(
            f"PDF upload failed on Gemini Files API: {pdf_path.name}"
        )
    return uploaded


def delete_uploaded_file(client: genai.Client, uploaded) -> None:
    try:
        client.files.delete(name=uploaded.name)
    except Exception:
        pass


def classify_error(error: Exception) -> str:
    if isinstance(error, (ValidationError, ValueError)):
        return "retry_output"
    msg = str(error).upper()
    if any(token in msg for token in ["401", "API_KEY_INVALID", "PERMISSION_DENIED"]):
        return "fatal"
    if any(token in msg for token in ["404", "NOT_FOUND"]):
        return "skip_model"
    if any(
        token in msg
        for token in ["503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "DEADLINE_EXCEEDED", "500"]
    ):
        return "retry_wait"
    return "fatal"


def generate_structured(
    client: genai.Client,
    contents: list,
    schema_cls: type[T],
    mode: str = "deep",
    retries_per_model: int = 2,
) -> tuple[T, str]:
    settings = get_settings()
    primary = settings.model_fast if mode == "fast" else settings.model_deep
    chain = build_model_chain(primary, settings.model_fallbacks)
    base_delay = settings.request_delay_sec

    last_error: Exception | None = None

    for model_name in chain:
        for attempt in range(1, retries_per_model + 1):
            try:
                print(f"Calling model: {model_name} (attempt {attempt}/{retries_per_model})...")
                response = client.models.generate_content(
                    model=model_name,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        response_schema=schema_cls,
                    ),
                )
                raw_text = (response.text or "").strip()
                if not raw_text:
                    raise ValueError(f"Model '{model_name}' returned an empty response.")
                parsed = schema_cls.model_validate_json(raw_text)
                return parsed, model_name
            except Exception as err:
                last_error = err
                kind = classify_error(err)
                if kind == "fatal":
                    raise RuntimeError(
                        f"Non-retryable error calling '{model_name}': {err}"
                    ) from err
                if kind == "skip_model":
                    print(f"Skipping model '{model_name}' (404 unavailable).")
                    break
                if attempt < retries_per_model:
                    wait_time = base_delay * attempt if kind == "retry_wait" else 3
                    print(
                        f"Model '{model_name}' failed ({str(err)[:120]}). "
                        f"Waiting {wait_time:.0f}s before retry..."
                    )
                    time.sleep(wait_time)
                else:
                    print(
                        f"Model '{model_name}' exhausted {retries_per_model} attempts. "
                        "Switching to next fallback model..."
                    )

    raise RuntimeError(
        f"All models in fallback chain failed. Last error: {last_error}"
    )


if __name__ == "__main__":
    class PingResult(BaseModel):
        status: str
        message: str

    client = create_client()
    result, used_model = generate_structured(
        client=client,
        contents=["Return status='OK' and message='Gemini structured connection works'."],
        schema_cls=PingResult,
        mode="fast",
    )
    print(f"Used model: {used_model}")
    print(f"Result: {json.dumps(result.model_dump(), ensure_ascii=False)}")