# SnapCodeOCR

Hotkey-driven screenshot OCR tool for code-heavy text:

1. Press one custom global hotkey.
2. Windows snipping UI opens.
3. Captured image is sent over HTTPS to your OCR service.
4. OCR result is copied to clipboard.

## Project layout

- `client_hotkey_ocr.py`: desktop client with global hotkey.
- `server.py`: FastAPI OCR relay service (OpenAI-compatible VLM backend).
- `config.toml`: client runtime config.
- `requirements.txt`: dependencies for both client and server.

## Client setup

1. Edit `config.toml`.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Start client:

```bash
python client_hotkey_ocr.py
```

Default hotkey is `Ctrl+Alt+O`.

## Server setup

Set environment variables:

- `OCR_API_TOKEN`: token expected by your client.
- `VLM_BASE_URL`: OpenAI-compatible endpoint, e.g. `https://your-vlm-endpoint/v1`.
- `VLM_API_KEY`: API key for the VLM endpoint.
- `VLM_MODEL`: model name, e.g. `qwen2.5-vl-7b-instruct`.

Run server:

```bash
uvicorn server:app --host 0.0.0.0 --port 8000
```

API endpoint:

- `POST /v1/ocr/code`
- Auth header: `Authorization: Bearer <OCR_API_TOKEN>`
- Form file field: `image`

## Notes

- Client enforces HTTPS URL by default.
- OCR output includes `text`, `markdown`, `language_hints`, and `confidence`.
- For best code OCR quality, use clear screenshots and avoid compression artifacts.
