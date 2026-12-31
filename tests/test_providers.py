"""Provider layer tests: mocked transport, no network, no real keys."""
import base64
import json
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

from animated_teacher import plan_lesson, providers  # noqa: E402

FAKE_KEY = "sk-test-not-a-real-key"


def chat_response(content: str) -> bytes:
    return json.dumps(
        {"choices": [{"message": {"content": content}}]}
    ).encode()


LLM_LESSON = json.dumps({
    "title": "Mocked Lesson",
    "steps": [
        {"title": "Start", "narration": "First idea.", "simple_explanation": "Like a seed.",
         "diagram": "flow", "key_terms": ["seed"], "socratic_question": "Why?",
         "board_notes": ["seed"]},
        {"title": "Grow", "narration": "Second idea.", "simple_explanation": "Like a sprout.",
         "diagram": "bogus-diagram", "key_terms": ["sprout"],
         "socratic_question": "How?", "board_notes": []},
    ],
    "quiz": [
        {"step_index": 0, "question": "First?", "options": ["a", "b", "c", "d"],
         "answer_index": 1, "explanation": "Because b."},
        {"step_index": 99, "question": "Clamped?", "options": ["a", "b"],
         "answer_index": 0, "explanation": "Clamped to last step."},
    ],
})


class NoKeyFallbackTests(unittest.TestCase):
    def test_status_booleans_only_without_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            status = providers.status()
        self.assertEqual(
            status,
            {"llm_configured": False, "vision_configured": False,
             "tts_configured": False, "local_fallback_available": True},
        )
        self.assertTrue(all(isinstance(v, bool) for v in status.values()))

    def test_lesson_falls_back_to_local_without_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            lesson = plan_lesson(topic="backpropagation")
        self.assertEqual(lesson.source, "builtin")

    def test_provider_calls_raise_without_key(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(providers.ProviderError):
                providers.generate_lesson(topic="anything")
            with self.assertRaises(providers.ProviderError):
                providers.synthesize_speech("hello")

    def test_app_status_and_fallback_payloads_without_key(self):
        import app

        with mock.patch.dict(os.environ, {}, clear=True):
            code, tts = app.tts_payload({"text": "hello class"})
            self.assertEqual(code, 200)
            self.assertEqual(tts, {"configured": False, "fallback": "speechSynthesis"})
            code, parsed = app.parse_document_payload(
                {"image_base64": base64.b64encode(b"img").decode()})
            self.assertEqual(code, 503)
            self.assertEqual(parsed["fallback"], "paste-text")


class MockedProviderTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.dict(os.environ, {"OPENAI_API_KEY": FAKE_KEY})
        patcher.start()
        self.addCleanup(patcher.stop)
        self.calls = []

    def transport_returning(self, body: bytes):
        def transport(url, headers, payload):
            self.calls.append((url, headers, json.loads(payload)))
            return body
        return transport

    def test_status_true_with_key_and_no_key_leak(self):
        status = providers.status()
        self.assertTrue(status["llm_configured"])
        self.assertNotIn(FAKE_KEY, json.dumps(status))

    def test_vision_parsing_mocked(self):
        image = base64.b64encode(b"fake-png-bytes").decode()
        text = providers.parse_document_image(
            image, mime_type="image/png",
            transport=self.transport_returning(chat_response("Notes line one.\nLine two.")),
        )
        self.assertEqual(text, "Notes line one.\nLine two.")
        url, headers, payload = self.calls[0]
        self.assertTrue(url.endswith("/chat/completions"))
        self.assertEqual(headers["Authorization"], f"Bearer {FAKE_KEY}")
        content = payload["messages"][0]["content"]
        self.assertTrue(content[1]["image_url"]["url"].startswith("data:image/png;base64,"))

    def test_vision_rejects_bad_base64_and_mime(self):
        with self.assertRaises(ValueError):
            providers.parse_document_image("!!!not-base64!!!")
        with self.assertRaises(ValueError):
            providers.parse_document_image(
                base64.b64encode(b"x").decode(), mime_type="application/pdf")

    def test_llm_lesson_generation_mocked_and_validated(self):
        lesson = providers.generate_lesson(
            topic="plants",
            transport=self.transport_returning(chat_response(LLM_LESSON)),
        )
        self.assertEqual(lesson.source, "llm")
        self.assertEqual(lesson.title, "Mocked Lesson")
        self.assertEqual(len(lesson.steps), 2)
        self.assertEqual(lesson.steps[1].diagram, "generic")  # bogus -> generic
        self.assertEqual(lesson.quiz[1].step_index, 1)  # clamped into range

    def test_llm_bad_json_raises_provider_error(self):
        with self.assertRaises(providers.ProviderError):
            providers.generate_lesson(
                topic="plants",
                transport=self.transport_returning(chat_response("not json")),
            )

    def test_planner_falls_back_when_provider_fails(self):
        def failing(url, headers, payload):
            raise providers.ProviderError("boom")

        with mock.patch.object(providers, "_urllib_transport", failing):
            lesson = plan_lesson(topic="newton's laws")
        self.assertEqual(lesson.source, "builtin")

    def test_tts_mocked_returns_audio_bytes(self):
        audio = providers.synthesize_speech(
            "Welcome to class",
            transport=self.transport_returning(b"ID3-fake-mp3"),
        )
        self.assertEqual(audio, b"ID3-fake-mp3")
        url, _, payload = self.calls[0]
        self.assertTrue(url.endswith("/audio/speech"))
        self.assertEqual(payload["input"], "Welcome to class")


if __name__ == "__main__":
    unittest.main()
