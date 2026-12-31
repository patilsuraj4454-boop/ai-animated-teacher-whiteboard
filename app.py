"""Web server: whiteboard dashboard at / and a JSON lesson API.

Run:  python app.py            (then open http://localhost:8000)
Port: set the PORT environment variable to change it.

Endpoints:
  GET  /                 dashboard.html
  GET  /health           liveness check (also /api/health)
  GET  /api/demo         built-in backpropagation lesson
  POST /api/lesson       {"topic": "..."} or {"text": "..."} -> lesson
  POST /api/quiz-check   {"topic"|"text", "question_id", "choice_index"}
                         -> grade + adaptive re-explain payload when wrong
  GET  /api/status       provider configured booleans only (no key material)
  POST /api/parse-document {"image_base64", "mime_type"} -> vision OCR text
                         (503 with local-fallback note when no key is set)
  POST /api/tts          {"text"} -> {"audio_base64", "format": "mp3"} when a
                         key is set, else {"configured": false,
                         "fallback": "speechSynthesis"}
"""
from __future__ import annotations

import base64
import hashlib
import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from animated_teacher import check_answer, plan_lesson, providers, topic_names  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(message)s")
LOGGER = logging.getLogger(__name__)


def _log(event: str, **fields) -> None:
    LOGGER.info(json.dumps({"event": event, **fields}))


MAX_BODY = int(os.environ.get("MAX_BODY_BYTES", str(1024 * 1024)))
MAX_TEXT_CHARS = 60_000


def _lesson_from_payload(payload: dict):
    topic = payload.get("topic")
    text = payload.get("text")
    if topic is not None and not isinstance(topic, str):
        raise ValueError("'topic' must be a string")
    if text is not None and not isinstance(text, str):
        raise ValueError("'text' must be a string")
    if text and len(text) > MAX_TEXT_CHARS:
        raise ValueError(f"'text' is too long (max {MAX_TEXT_CHARS} characters)")
    if not (topic and topic.strip()) and not (text and text.strip()):
        raise ValueError("provide a 'topic' or 'text' to build a lesson")
    return plan_lesson(topic=topic, text=text)


# Lessons are cached by id so quiz grading checks the exact lesson the
# learner saw (important when an LLM generated it). In-memory only.
_LESSON_CACHE: dict[str, object] = {}


def _cache_lesson(lesson) -> str:
    fingerprint = json.dumps(lesson.to_dict(reveal_answers=True), sort_keys=True)
    lesson_id = hashlib.sha256(fingerprint.encode()).hexdigest()[:16]
    _LESSON_CACHE[lesson_id] = lesson
    if len(_LESSON_CACHE) > 50:
        _LESSON_CACHE.pop(next(iter(_LESSON_CACHE)))
    return lesson_id


def lesson_payload(payload: dict) -> dict:
    lesson = _lesson_from_payload(payload)
    data = lesson.to_dict()
    data["lesson_id"] = _cache_lesson(lesson)
    data["builtin_topics"] = topic_names()
    return data


def quiz_check_payload(payload: dict) -> dict:
    question_id = payload.get("question_id")
    if not isinstance(question_id, str) or not question_id:
        raise ValueError("'question_id' is required")
    if "choice_index" not in payload:
        raise ValueError("'choice_index' is required")
    cached = _LESSON_CACHE.get(str(payload.get("lesson_id") or ""))
    lesson = cached if cached is not None else _lesson_from_payload(payload)
    return check_answer(lesson, question_id, payload["choice_index"])


def parse_document_payload(payload: dict) -> tuple[int, dict]:
    image = payload.get("image_base64")
    if not isinstance(image, str) or not image:
        raise ValueError("'image_base64' is required")
    if not providers.status()["vision_configured"]:
        return 503, {
            "configured": False,
            "error": "vision parsing needs OPENAI_API_KEY; paste the text instead",
            "fallback": "paste-text",
        }
    try:
        text = providers.parse_document_image(
            image, mime_type=str(payload.get("mime_type") or "image/png"))
    except providers.ProviderError as exc:
        return 502, {"configured": True, "error": str(exc), "fallback": "paste-text"}
    return 200, {"configured": True, "text": text}


def tts_payload(payload: dict) -> tuple[int, dict]:
    text = payload.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("'text' is required")
    if len(text) > 4000:
        raise ValueError("'text' is too long (max 4000 characters)")
    if not providers.status()["tts_configured"]:
        return 200, {"configured": False, "fallback": "speechSynthesis"}
    try:
        audio = providers.synthesize_speech(text)
    except providers.ProviderError as exc:
        return 502, {"configured": True, "error": str(exc),
                     "fallback": "speechSynthesis"}
    return 200, {
        "configured": True,
        "format": "mp3",
        "audio_base64": base64.b64encode(audio).decode("ascii"),
    }


def demo_payload() -> dict:
    return lesson_payload({"topic": "backpropagation"})


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, code: int, payload: dict) -> None:
        self._send(code, json.dumps(payload).encode(), "application/json")

    def do_GET(self) -> None:  # noqa: N802 - http.server API
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html", "/dashboard.html"):
            page = (ROOT / "dashboard.html").read_bytes()
            self._send(200, page, "text/html; charset=utf-8")
        elif path in ("/health", "/api/health"):
            self._json(200, {"status": "ok", "service": "ai-animated-teacher-whiteboard"})
        elif path == "/api/demo":
            self._json(200, demo_payload())
        elif path == "/api/status":
            self._json(200, providers.status())
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:  # noqa: N802 - http.server API
        path = self.path.split("?", 1)[0]
        if path not in ("/api/lesson", "/api/quiz-check", "/api/parse-document", "/api/tts"):
            self._json(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            self._json(400, {"error": "invalid Content-Length"})
            return
        if length <= 0 or length > MAX_BODY:
            self._json(413, {"error": "request body missing or too large"})
            return
        try:
            payload = json.loads(self.rfile.read(length))
            if not isinstance(payload, dict):
                raise ValueError("JSON object body is required")
            if path == "/api/lesson":
                self._json(200, lesson_payload(payload))
            elif path == "/api/quiz-check":
                self._json(200, quiz_check_payload(payload))
            elif path == "/api/parse-document":
                code, result = parse_document_payload(payload)
                self._json(code, result)
            else:
                code, result = tts_payload(payload)
                self._json(code, result)
        except (ValueError, json.JSONDecodeError) as exc:
            self._json(400, {"error": str(exc)})
        except Exception:  # keep the server up on bad input
            LOGGER.exception("unhandled error")
            self._json(500, {"error": "internal server error"})

    def log_message(self, format, *args) -> None:  # noqa: A002 - http.server API
        _log("http_request", method=self.command, path=self.path,
             client=self.client_address[0])


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), Handler)
    _log("server_start", host=host, port=port)
    print(f"Animated Teacher Whiteboard running at http://localhost:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()
