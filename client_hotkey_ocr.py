import hashlib
import io
import os
import threading
import time
from pathlib import Path

import pyperclip
import requests
from PIL import ImageGrab
from pynput import keyboard

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


def load_config(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"Config not found: {path}")
    with path.open("rb") as f:
        return tomllib.load(f)


def clipboard_image_bytes() -> bytes | None:
    data = ImageGrab.grabclipboard()
    if hasattr(data, "save"):
        buf = io.BytesIO()
        data.save(buf, format="PNG")
        return buf.getvalue()
    return None


def md5_hex(raw: bytes | None) -> str | None:
    if raw is None:
        return None
    return hashlib.md5(raw).hexdigest()


class OcrHotkeyClient:
    def __init__(self, cfg: dict):
        service = cfg.get("service", {})
        hotkey_cfg = cfg.get("hotkey", {})
        behavior = cfg.get("behavior", {})

        self.url = service.get("url", "").strip()
        self.token = service.get("token", "").strip()
        self.timeout = int(service.get("timeout_sec", 30))

        self.trigger = hotkey_cfg.get("trigger", "<ctrl>+<alt>+o")
        self.copy_field = behavior.get("copy_field", "text")
        self.poll_interval = max(int(behavior.get("poll_interval_ms", 200)), 50) / 1000.0
        self.max_wait = max(int(behavior.get("max_wait_sec", 20)), 3)

        if not self.url:
            raise ValueError("service.url is required")
        if not self.url.lower().startswith("https://"):
            raise ValueError("service.url must start with https://")

        self._busy = threading.Lock()

    def _wait_for_new_clipboard_image(self, old_hash: str | None) -> bytes | None:
        deadline = time.time() + self.max_wait
        while time.time() < deadline:
            raw = clipboard_image_bytes()
            h = md5_hex(raw)
            if raw and h != old_hash:
                return raw
            time.sleep(self.poll_interval)
        return None

    def _run_capture_and_ocr(self):
        if not self._busy.acquire(blocking=False):
            print("OCR task is already running; ignored.")
            return

        try:
            old_hash = md5_hex(clipboard_image_bytes())

            os.startfile("ms-screenclip:")
            raw = self._wait_for_new_clipboard_image(old_hash)
            if not raw:
                print("No new screenshot detected (timeout or canceled).")
                return

            headers = {}
            if self.token:
                headers["Authorization"] = f"Bearer {self.token}"

            files = {"image": ("shot.png", raw, "image/png")}
            resp = requests.post(
                self.url,
                headers=headers,
                files=files,
                timeout=self.timeout,
            )
            resp.raise_for_status()
            result = resp.json()

            content = result.get(self.copy_field) or result.get("text") or ""
            pyperclip.copy(content)
            print(f"OCR success; copied {self.copy_field}. length={len(content)}")
        except Exception as e:
            print(f"OCR failed: {e}")
        finally:
            self._busy.release()

    def on_hotkey(self):
        threading.Thread(target=self._run_capture_and_ocr, daemon=True).start()

    def run(self):
        print(f"SnapCodeOCR started. Hotkey: {self.trigger}")
        print("Press Ctrl+C to exit.")
        listener = keyboard.GlobalHotKeys({self.trigger: self.on_hotkey})
        listener.start()
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            listener.stop()
            print("Bye.")


def main():
    cfg_path = Path(__file__).with_name("config.toml")
    cfg = load_config(cfg_path)
    client = OcrHotkeyClient(cfg)
    client.run()


if __name__ == "__main__":
    main()
