import os
import sys
import time
from dotenv import load_dotenv
from google import genai

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY", "").strip()
if not api_key or api_key == "your_api_key_here":
    print("LOI: Chua dien GEMINI_API_KEY that trong file .env")
    sys.exit(1)

client = genai.Client()

CANDIDATE_MODELS = [
    "gemini-3.8-flash",
    "gemini-3.7-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash",
    "gemini-4-hydrogen",
    "gemini-4-helium",
    "gemini-2.5-pro",
    "gemini-2.5-flash",
    # "gemini-4-argon",
    # "gemini-4-carbon",
    # "gemini-4-neon",
    "gemini-helium",
]

print("=== TEST CAC MODEL UNG VIEN CHO GEMINI_MODEL_DEEP ===\n")

for model_name in CANDIDATE_MODELS:
    start = time.perf_counter()
    try:
        resp = client.models.generate_content(
            model=model_name,
            contents="Reply with OK only.",
        )
        elapsed = time.perf_counter() - start
        text = (resp.text or "").strip()
        meta = getattr(resp, "usage_metadata", None)
        thoughts = getattr(meta, "thoughts_token_count", None)
        out_tokens = getattr(meta, "candidates_token_count", None)
        print(
            f"[OK]   {model_name:<22} | {elapsed:5.2f}s | "
            f"out={out_tokens} | thinking={thoughts} | reply={text!r}"
        )
    except Exception as e:
        elapsed = time.perf_counter() - start
        msg = str(e).replace("\n", " ")
        if "503" in msg:
            tag = "[503]"
            short = "Qua tai tam thoi (high demand)"
        elif "429" in msg:
            tag = "[429]"
            short = "Het / cham han muc Free"
        elif "404" in msg:
            tag = "[404]"
            short = "Khong ton tai / khong ho tro generateContent"
        elif "403" in msg:
            tag = "[403]"
            short = "Khong du quyen (co the chi danh cho goi tra phi)"
        else:
            tag = "[ERR]"
            short = msg[:160]
        print(f"{tag:<6} {model_name:<22} | {elapsed:5.2f}s | {short}")

    # Nghi ngan de tranh bi chan vi goi don dap tren Free tier
    time.sleep(2)