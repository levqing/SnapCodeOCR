import base64
import io
import json
import os

from fastapi import FastAPI, File, Header, HTTPException, UploadFile
from openai import OpenAI
from PIL import Image, ImageFilter, ImageOps

app = FastAPI(title="SnapCodeOCR Server")

OCR_API_TOKEN = os.getenv("OCR_API_TOKEN", "replace_me")
VLM_BASE_URL = os.getenv("VLM_BASE_URL", "https://your-vlm-endpoint/v1")
VLM_API_KEY = os.getenv("VLM_API_KEY", "replace_me")
VLM_MODEL = os.getenv("VLM_MODEL", "qwen2.5-vl-7b-instruct")

client = OpenAI(base_url=VLM_BASE_URL, api_key=VLM_API_KEY)

SYSTEM_PROMPT = (
    "You are a high-precision OCR engine for code screenshots. "
    "Preserve symbols, indentation, and line breaks. "
    "Do not explain, do not rewrite. "
    "Return strict JSON only: "
    '{"text":"...","markdown":"...","language_hints":["..."],"confidence":0.0}'
)


def preprocess_image(raw: bytes) -> bytes:
    img = Image.open(io.BytesIO(raw))
    img = ImageOps.exif_transpose(img).convert("L")
    img = ImageOps.autocontrast(img)
    img = img.filter(ImageFilter.SHARPEN)
    out = io.BytesIO()
    img.save(out, format="PNG", optimize=True)
    return out.getvalue()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/v1/ocr/code")
async def ocr_code(
    image: UploadFile = File(...),
    authorization: str | None = Header(default=None),
) -> dict:
    if authorization != f"Bearer {OCR_API_TOKEN}":
        raise HTTPException(status_code=401, detail="Unauthorized")

    if image.content_type not in {"image/png", "image/jpeg", "image/webp"}:
        raise HTTPException(status_code=400, detail="Unsupported image type")

    raw = await image.read()
    if len(raw) > 8 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Image too large")

    processed = preprocess_image(raw)
    b64 = base64.b64encode(processed).decode("utf-8")

    resp = client.chat.completions.create(
        model=VLM_MODEL,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Extract all visible text from this screenshot with code fidelity."},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64}"},
                    },
                ],
            },
        ],
    )

    content = resp.choices[0].message.content or "{}"
    try:
        data = json.loads(content)
    except json.JSONDecodeError:
        data = {
            "text": content,
            "markdown": content,
            "language_hints": [],
            "confidence": 0.0,
        }

    if "text" not in data:
        data["text"] = ""
    if "markdown" not in data:
        data["markdown"] = data["text"]
    if "language_hints" not in data:
        data["language_hints"] = []
    if "confidence" not in data:
        data["confidence"] = 0.0

    return data
