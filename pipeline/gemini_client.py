import json
import os
import time
from pathlib import Path
from typing import TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, ValidationError

load_dotenv()

T = TypeVar("T", bound=BaseModel)


def load_model_config() -> dict:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key or api_key == "your_api_key_here":
        raise RuntimeError("Chưa điền GEMINI_API_KEY thật trong file .env")

    fast_model = os.getenv("GEMINI_MODEL_FAST", "gemini-3.5-flash-lite").strip()
    deep_model = os.getenv("GEMINI_MODEL_DEEP", "gemini-3.6-flash").strip()
    raw_fallbacks = os.getenv("GEMINI_MODEL_FALLBACKS", "")
    fallbacks = [m.strip() for m in raw_fallbacks.split(",") if m.strip()]
    delay_sec = float(os.getenv("GEMINI_REQUEST_DELAY_SEC", "15"))

    return {
        "fast_model": fast_model,
        "deep_model": deep_model,
        "fallbacks": fallbacks,
        "delay_sec": delay_sec,
    }


def build_model_chain(primary: str, fallbacks: list[str]) -> list[str]:
    chain: list[str] = []
    for name in [primary, *fallbacks]:
        if name and name not in chain:
            chain.append(name)
    return chain


def create_client() -> genai.Client:
    load_model_config()
    return genai.Client()


def get_file_state(uploaded) -> str:
    state = getattr(uploaded, "state", None)
    if state is None:
        return ""
    return str(getattr(state, "name", state)).upper()


def upload_pdf(client: genai.Client, pdf_path: Path):
    with open(pdf_path, "rb") as file_obj:
        uploaded = client.files.upload(
            file=file_obj,
            config=types.UploadFileConfig(mime_type="application/pdf"),
        )
    while get_file_state(uploaded) == "PROCESSING":
        time.sleep(2)
        uploaded = client.files.get(name=uploaded.name)
    if get_file_state(uploaded) == "FAILED":
        raise RuntimeError(f"Tải file PDF thất bại trên Gemini Files API: {pdf_path.name}")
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
    cfg = load_model_config()
    primary = cfg["fast_model"] if mode == "fast" else cfg["deep_model"]
    chain = build_model_chain(primary, cfg["fallbacks"])
    base_delay = cfg["delay_sec"]

    last_error: Exception | None = None

    for model_name in chain:
        for attempt in range(1, retries_per_model + 1):
            try:
                print(f"Đang gọi model: {model_name} (lần {attempt}/{retries_per_model})...")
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
                    raise ValueError(f"Model {model_name} trả về nội dung rỗng")
                parsed = schema_cls.model_validate_json(raw_text)
                return parsed, model_name
            except Exception as err:
                last_error = err
                kind = classify_error(err)
                if kind == "fatal":
                    raise RuntimeError(
                        f"Lỗi không thể tự thử lại khi gọi {model_name}: {err}"
                    ) from err
                if kind == "skip_model":
                    print(f"Bỏ qua model {model_name} vì không khả dụng (404).")
                    break
                if attempt < retries_per_model:
                    wait_time = base_delay * attempt if kind == "retry_wait" else 3
                    print(
                        f"Model {model_name} gặp lỗi ({str(err)[:120]}). "
                        f"Đợi {wait_time:.0f}s rồi thử lại..."
                    )
                    time.sleep(wait_time)
                else:
                    print(
                        f"Model {model_name} thất bại sau {retries_per_model} lần. "
                        "Chuyển sang model dự phòng tiếp theo..."
                    )

    raise RuntimeError(
        f"Tất cả model trong danh sách dự phòng đều thất bại. Lỗi cuối: {last_error}"
    )


if __name__ == "__main__":
    class PingResult(BaseModel):
        status: str
        message: str

    client = create_client()
    result, used_model = generate_structured(
        client=client,
        contents=["Trả về status là 'OK' và message là 'Kết nối Gemini thành công'"],
        schema_cls=PingResult,
        mode="fast",
    )
    print(f"Model đã dùng: {used_model}")
    print(f"Kết quả: {json.dumps(result.model_dump(), ensure_ascii=False)}")