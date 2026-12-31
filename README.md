# AI Animated Teacher & Socratic Whiteboard

A teacher that draws while it explains. Give it a topic — or paste your
own notes, or upload a photo of them — and it builds a step-by-step
lesson on an animated whiteboard: each step pairs narration with a
moving diagram (neural-net nodes and weights, a database table splitting
into normal forms, force arrows on a block), ends with a Socratic
question to think about, and finishes with a quiz. Answer wrong and the
board re-explains that step a simpler way, with a *different* diagram,
before you retry.

## Quickstart

```bash
git clone <this-repo-url>
cd ai-animated-teacher-whiteboard
python app.py
```

Open http://localhost:8000. No dependencies and no API key are needed
for the local experience: built-in topics (backpropagation, DBMS
normalization, Newton's laws), lessons from pasted text, animated
diagrams, quiz with adaptive re-explain, browser-voice narration and
progress tracking all run offline on the Python standard library.

With Docker instead:

```bash
docker build -t ai-animated-teacher-whiteboard .
docker run -p 8000:8000 ai-animated-teacher-whiteboard
```

## Going to full production: add your API key

The same codebase upgrades to hosted models when a key is present —
vision document parsing, LLM lesson generation and natural TTS
narration — with automatic fallback to the local behaviour above if a
call fails:

```bash
cp .env.example .env        # then edit .env, or export directly:
export OPENAI_API_KEY=sk-...        # your own key, from your provider account
python app.py
```

Optional overrides: `OPENAI_MODEL` (lesson generation, default
`gpt-4o-mini`), `OPENAI_VISION_MODEL` (defaults to `OPENAI_MODEL`),
`OPENAI_TTS_MODEL` (default `tts-1`), `OPENAI_TTS_VOICE` (default
`alloy`). The key is read from the environment only, never logged, and
`GET /api/status` reports configured/not-configured booleans only — the
dashboard badges show which mode each capability is in.

What the key switches on:

| Capability | With key | Without key (fallback) |
| --- | --- | --- |
| Lesson generation | LLM writes steps, Socratic questions and quiz as validated JSON | Template pedagogy planner: built-in topics + TF-IDF chunking of pasted text |
| Photo of notes | Vision model transcribes the image to text, then teaches it | Paste the text yourself (`503` + fallback note from the API) |
| Narration | Natural TTS audio (MP3) per step | Browser `speechSynthesis` voice |

For a public deployment you would still add the usual production
shell around this: HTTPS/reverse proxy, authentication and per-user
rate limiting (provider calls cost money), durable storage for learner
progress (currently in-memory per session), and monitoring. Provider
errors never break a lesson — they fall back locally and are logged
without key material.

## How it works

- **Template pedagogy planner** (`src/animated_teacher/planner.py`,
  `topics.py`): built-in topics are hand-written scripts — hook,
  build-up steps, Socratic question per step, simpler analogy per step,
  quiz tied to steps. Generic text is chunked into steps (paragraphs,
  then sentences, merged to at most 8), and a local TF-IDF model
  (`tfidf.py`, standard library only) picks each chunk's key terms;
  quiz questions are generated from those terms with distractors drawn
  from other steps.
- **Provider layer** (`providers.py`): OpenAI chat/vision/TTS over
  `urllib` — no SDK dependency. LLM lesson JSON is validated and
  clamped locally before use; the transport is injectable, so tests
  mock provider responses with no network and no real keys.
- **Adaptive re-explain** (`quiz.py`): a wrong answer returns the
  step's simpler explanation plus an alternate diagram kind, so the
  learner sees the idea from another angle.
- **Whiteboard** (`dashboard.html`): single file, inline CSS/JS, no
  CDN. Animated SVG scenes per diagram kind (`neural`, `table-split`,
  `force`, `flow`, `generic`), speech toggle (TTS API first, browser
  voice fallback), photo upload, progress bar. Opened as a file it
  shows an offline demo step; served by `app.py` it is fully live.
- **Progress** (`progress.py`): steps viewed, attempts, re-explains per
  step and percent complete, tracked in memory and mirrored in the page.

## API

| Endpoint | Body / result |
| --- | --- |
| `GET /` | Dashboard |
| `GET /health`, `GET /api/health` | `{"status": "ok", ...}` |
| `GET /api/status` | Provider configured booleans only |
| `GET /api/demo` | Built-in backpropagation lesson |
| `POST /api/lesson` | `{"topic": "..."}` or `{"text": "..."}` → lesson (steps, quiz without answers, `lesson_id`, `source`: `builtin`/`text`/`llm`) |
| `POST /api/quiz-check` | `{"lesson_id", "question_id", "choice_index"}` → grade + `re_explain` payload when wrong |
| `POST /api/parse-document` | `{"image_base64", "mime_type"}` → transcribed text, or `503` fallback note without a key |
| `POST /api/tts` | `{"text"}` → `{"audio_base64", "format": "mp3"}`, or `{"configured": false, "fallback": "speechSynthesis"}` |

`HOST`/`PORT` configure the server; request bodies are size-limited
(`MAX_BODY_BYTES`) and validation errors return safe JSON.

## Run instructions

```bash
# CLI lesson plan (built-in topic or your own text file)
PYTHONPATH=src python3 -m animated_teacher --topic "dbms normalization"
PYTHONPATH=src python3 -m animated_teacher --text-file data/sample_text.txt

# Tests (mocked provider, no network, no real keys)
python3 -m unittest discover -s tests -v
```

## Architecture

```text
app.py                          HTTP server: dashboard + JSON API, lesson cache
dashboard.html                  single-file animated whiteboard (inline CSS/JS)
data/                           sample topics list + sample text (photosynthesis)
src/animated_teacher/
  models.py                     Step, QuizQuestion, Lesson
  topics.py                     built-in lesson scripts + alias matching
  planner.py                    template planner + generic text chunking + quiz gen
  tfidf.py                      local TF-IDF key-term extraction
  providers.py                  hosted LLM / vision / TTS via urllib, with fallback
  quiz.py                       grading + adaptive re-explain
  progress.py                   in-memory progress tracking
  cli.py                        command-line lesson printer
tests/test_teacher.py           planner, quiz, progress, API payloads
tests/test_providers.py         mocked provider parsing + no-key fallback
```

## Honest limitations

- Without a key, lesson generation is templates + TF-IDF, not a
  language model: generic-text quizzes test key-term recognition, and
  unknown topics get a clearly labelled generic scaffold lesson.
- Diagrams are animated SVG scenes for five diagram kinds, not a
  Manim-style render farm; a production video pipeline would render
  scenes server-side (e.g. Manim) and stream them.
- Vision parsing and natural TTS need the provider key described
  above; locally, narration quality is whatever the browser voice
  offers, and photos cannot be read.
- Progress and the lesson cache are in-memory; multi-user accounts,
  durable history and spaced repetition are production additions, not
  faked here.
