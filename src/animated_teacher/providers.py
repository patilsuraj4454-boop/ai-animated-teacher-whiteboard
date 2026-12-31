"""Optional hosted-model provider layer (OpenAI), standard library only.

When ``OPENAI_API_KEY`` is set in the environment, three capabilities
upgrade from local simulation to real hosted models:

* **Vision document parsing** — a photo/scan of notes or a textbook page
  is sent to a vision-capable chat model and returned as plain text,
  which then feeds the normal lesson planner.
* **LLM lesson generation** — the model writes the lesson plan (steps,
  Socratic questions, quiz) as structured JSON, validated locally
  before use.
* **TTS narration** — natural speech audio from the speech endpoint;
  the dashboard plays it instead of the browser voice.

When the key is absent — or any provider call fails — everything falls
back to the local template planner and the browser's ``speechSynthesis``,
so the app always works offline with zero configuration. The key is
read from the environment only, is never logged, and ``status()``
reports configured/not-configured booleans only.

HTTP goes through ``urllib.request``; the transport is injectable so
tests can mock provider responses without network or real keys.
"""
from __future__ import annotations

import base64
import json
import os
import urllib.error
import urllib.request
from collections.abc import Callable

from .models import Lesson, QuizQuestion, Step

DEFAULT_CHAT_MODEL = "gpt-4o-mini"
DEFAULT_TTS_MODEL = "tts-1"
DEFAULT_TTS_VOICE = "alloy"
TIMEOUT_SECONDS = 60

# transport(url, headers, body_bytes) -> response_bytes
Transport = Callable[[str, dict, bytes], bytes]


class ProviderError(RuntimeError):
    """A provider call failed; callers fall back to local behaviour."""


def _api_key() -> str | None:
    key = os.environ.get("OPENAI_API_KEY", "").strip()
    return key or None


def _api_base() -> str:
    return (
        os.environ.get("OPENAI_BASE_URL")
        or os.environ.get("OPENAI_API_BASE")
        or "https://api.openai.com/v1"
    ).rstrip("/")


def status() -> dict:
    """Configured booleans only — never key material or model secrets."""
    configured = _api_key() is not None
    return {
        "llm_configured": configured,
        "vision_configured": configured,
        "tts_configured": configured,
        "local_fallback_available": True,
    }


def _urllib_transport(url: str, headers: dict, body: bytes) -> bytes:
    request = urllib.request.Request(url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            return response.read()
    except urllib.error.HTTPError as exc:
        raise ProviderError(f"provider returned HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise ProviderError(f"provider request failed: {exc}") from exc


def _post_json(path: str, payload: dict, transport: Transport | None) -> dict:
    key = _api_key()
    if not key:
        raise ProviderError("OPENAI_API_KEY is not configured")
    body = json.dumps(payload).encode("utf-8")
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    raw = (transport or _urllib_transport)(f"{_api_base()}{path}", headers, body)
    try:
        return json.loads(raw.decode("utf-8"))
    except (ValueError, UnicodeDecodeError) as exc:
        raise ProviderError("provider returned invalid JSON") from exc


def _chat_text(payload: dict, transport: Transport | None) -> str:
    data = _post_json("/chat/completions", payload, transport)
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise ProviderError("unexpected provider response shape") from exc


def parse_document_image(
    image_base64: str,
    mime_type: str = "image/png",
    transport: Transport | None = None,
) -> str:
    """Vision-parse a photo/scan of notes into plain lesson text."""
    if mime_type not in ("image/png", "image/jpeg", "image/webp", "image/gif"):
        raise ValueError("mime_type must be png, jpeg, webp or gif")
    try:
        base64.b64decode(image_base64, validate=True)
    except (ValueError, TypeError) as exc:
        raise ValueError("image_base64 is not valid base64") from exc
    model = os.environ.get("OPENAI_VISION_MODEL") or os.environ.get(
        "OPENAI_MODEL", DEFAULT_CHAT_MODEL
    )
    text = _chat_text(
        {
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Transcribe all readable text from this study "
                                "material exactly, preserving paragraph breaks. "
                                "Return only the transcription."
                            ),
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:{mime_type};base64,{image_base64}"
                            },
                        },
                    ],
                }
            ],
        },
        transport,
    )
    if not text.strip():
        raise ProviderError("vision model returned no text")
    return text.strip()


_LESSON_PROMPT = """You are a Socratic teacher writing an animated-whiteboard lesson.
Return ONLY valid JSON with this shape:
{"title": str,
 "steps": [{"title": str, "narration": str, "simple_explanation": str,
            "diagram": "neural"|"table-split"|"force"|"flow"|"generic",
            "key_terms": [str], "socratic_question": str,
            "board_notes": [str]}],
 "quiz": [{"step_index": int, "question": str, "options": [str, str, str, str],
           "answer_index": int, "explanation": str}]}
Use 4-6 steps and 4 quiz questions. Narration is spoken aloud, so keep
each step to 2-4 clear sentences. simple_explanation is an analogy used
when a learner answers wrong."""


def _lesson_from_json(raw: str) -> Lesson:
    try:
        data = json.loads(raw)
        steps = [
            Step(
                index=i,
                title=str(s["title"]),
                narration=str(s["narration"]),
                simple_explanation=str(s.get("simple_explanation", s["narration"])),
                diagram=str(s.get("diagram", "generic"))
                if s.get("diagram") in ("neural", "table-split", "force", "flow", "generic")
                else "generic",
                key_terms=[str(t) for t in s.get("key_terms", [])][:6],
                socratic_question=str(s.get("socratic_question", "")),
                board_notes=[str(n) for n in s.get("board_notes", [])][:4],
            )
            for i, s in enumerate(data["steps"])
        ]
        quiz = []
        for n, q in enumerate(data.get("quiz", [])):
            options = [str(o) for o in q["options"]]
            answer = int(q["answer_index"])
            if len(options) < 2 or not 0 <= answer < len(options):
                continue
            quiz.append(
                QuizQuestion(
                    id=f"q{len(quiz) + 1}",
                    step_index=min(max(int(q.get("step_index", 0)), 0), len(steps) - 1),
                    question=str(q["question"]),
                    options=options,
                    answer_index=answer,
                    explanation=str(q.get("explanation", "")),
                )
            )
    except (ValueError, KeyError, TypeError) as exc:
        raise ProviderError("LLM lesson JSON failed validation") from exc
    if not steps:
        raise ProviderError("LLM lesson had no steps")
    terms: list[str] = []
    for step in steps:
        for term in step.key_terms:
            if term not in terms:
                terms.append(term)
    return Lesson(
        title=str(data.get("title", "Lesson")),
        source="llm",
        steps=steps,
        quiz=quiz,
        key_terms=terms[:12],
        estimated_minutes=max(3, len(steps) * 2),
    )


def generate_lesson(
    topic: str | None = None,
    text: str | None = None,
    transport: Transport | None = None,
) -> Lesson:
    """Generate a lesson with the hosted LLM. Raises ProviderError on failure."""
    material = text.strip() if text and text.strip() else f"Topic: {topic}"
    model = os.environ.get("OPENAI_MODEL", DEFAULT_CHAT_MODEL)
    raw = _chat_text(
        {
            "model": model,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": _LESSON_PROMPT},
                {"role": "user", "content": material[:20000]},
            ],
        },
        transport,
    )
    return _lesson_from_json(raw)


def synthesize_speech(text: str, transport: Transport | None = None) -> bytes:
    """Natural TTS audio (MP3 bytes) for one narration chunk."""
    if not text.strip():
        raise ValueError("text is required for speech synthesis")
    key = _api_key()
    if not key:
        raise ProviderError("OPENAI_API_KEY is not configured")
    payload = {
        "model": os.environ.get("OPENAI_TTS_MODEL", DEFAULT_TTS_MODEL),
        "voice": os.environ.get("OPENAI_TTS_VOICE", DEFAULT_TTS_VOICE),
        "input": text[:4000],
        "response_format": "mp3",
    }
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }
    audio = (transport or _urllib_transport)(
        f"{_api_base()}/audio/speech", headers, json.dumps(payload).encode("utf-8")
    )
    if not audio:
        raise ProviderError("TTS provider returned no audio")
    return audio
