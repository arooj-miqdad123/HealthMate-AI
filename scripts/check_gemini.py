r"""Quick live health-check script for the configured Google Gemini model.

Usage:
    .\.venv\Scripts\python.exe scripts\check_gemini.py

Makes a single tiny request using GEMINI_API_KEY and GEMINI_MODEL from .env.
Prints OK or FAIL plus a safe reason — never prints the API key or headers.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from google import genai

from utils.config import get_gemini_api_key, get_gemini_model


def main() -> int:
    api_key = get_gemini_api_key()
    model = get_gemini_model()

    if not api_key:
        print("FAIL: GEMINI_API_KEY is missing or still set to a placeholder.")
        return 1

    try:
        client = genai.Client(api_key=api_key)
        response = client.models.generate_content(
            model=model,
            contents="Reply with the single word OK.",
        )
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            print(f"FAIL: Empty response from model '{model}'.")
            return 1
        print(f"OK: Model '{model}' responded successfully.")
        return 0
    except Exception as exc:
        code = getattr(exc, "code", None)
        status = getattr(exc, "status", None)
        detail = f"{type(exc).__name__}"
        if code is not None:
            detail += f" (HTTP {code}" + (f" {status}" if status else "") + ")"
        print(f"FAIL: Model '{model}' call failed with {detail}.")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
