"""Template pedagogy planner.

Two routes to a lesson:

* a built-in topic template (hand-written steps, diagrams and quiz), or
* generic text: the pasted material is chunked into steps, TF-IDF picks
  each chunk's key terms, and quiz questions are generated from those
  terms with distractors drawn from other steps.

No language model is involved; everything is deterministic and offline.
"""
from __future__ import annotations

import re

from .models import Lesson, QuizQuestion, Step
from .tfidf import key_terms_for_chunks, overall_key_terms
from .topics import find_topic

MAX_STEPS = 8
MIN_CHUNK_CHARS = 40


def _builtin_lesson(topic: dict) -> Lesson:
    steps = [
        Step(
            index=i,
            title=title,
            narration=narration,
            simple_explanation=simple,
            diagram=diagram,
            key_terms=list(terms),
            socratic_question=socratic,
            board_notes=list(notes),
        )
        for i, (title, narration, simple, diagram, terms, socratic, notes)
        in enumerate(topic["steps"])
    ]
    quiz = [
        QuizQuestion(
            id=f"q{n + 1}",
            step_index=step_index,
            question=question,
            options=list(options),
            answer_index=answer,
            explanation=explanation,
        )
        for n, (step_index, question, options, answer, explanation)
        in enumerate(topic["quiz"])
    ]
    terms: list[str] = []
    for step in steps:
        for term in step.key_terms:
            if term not in terms:
                terms.append(term)
    return Lesson(
        title=topic["title"],
        source="builtin",
        steps=steps,
        quiz=quiz,
        key_terms=terms[:12],
        estimated_minutes=max(3, len(steps) * 2),
    )


def chunk_text(text: str, max_steps: int = MAX_STEPS) -> list[str]:
    """Split pasted text into teachable chunks (paragraphs, then sentences)."""
    paragraphs = [p.strip() for p in re.split(r"\n\s*\n", text.strip()) if p.strip()]
    chunks: list[str] = []
    for paragraph in paragraphs:
        flat = " ".join(paragraph.split())
        if len(flat) <= 600:
            chunks.append(flat)
            continue
        sentences = [s.strip() for s in re.split(r"(?<=[.!?])\s+", flat) if s.strip()]
        buffer = ""
        for sentence in sentences:
            if buffer and len(buffer) + len(sentence) > 420:
                chunks.append(buffer)
                buffer = sentence
            else:
                buffer = f"{buffer} {sentence}".strip()
        if buffer:
            chunks.append(buffer)
    chunks = [c for c in chunks if len(c) >= MIN_CHUNK_CHARS] or chunks
    if len(chunks) > max_steps:
        # Merge neighbouring chunks evenly instead of dropping material.
        merged: list[str] = []
        per = len(chunks) / max_steps
        for i in range(max_steps):
            group = chunks[int(i * per): int((i + 1) * per)] or [chunks[-1]]
            merged.append(" ".join(group))
        chunks = merged
    return chunks


def _title_from_chunk(chunk: str, terms: list[str], index: int) -> str:
    if terms:
        return "Step {}: {}".format(index + 1, ", ".join(terms[:2]).title())
    first = " ".join(chunk.split()[:6]).rstrip(",.;:")
    return f"Step {index + 1}: {first}…"


def _generic_quiz(steps: list[Step]) -> list[QuizQuestion]:
    """Cloze-style questions: which term belongs to this step's idea?"""
    quiz: list[QuizQuestion] = []
    all_terms = [term for step in steps for term in step.key_terms]
    for step in steps:
        if not step.key_terms:
            continue
        answer = step.key_terms[0]
        distractors = [t for t in all_terms if t != answer and t not in step.key_terms]
        # Deterministic spread of distractors from other steps.
        picked: list[str] = []
        stride = max(1, len(distractors) // 3) if distractors else 1
        for i in range(0, len(distractors), stride):
            if len(picked) < 3:
                picked.append(distractors[i])
        if len(picked) < 2:
            continue
        options = picked + [answer]
        # Rotate so the answer is not always last, deterministically.
        shift = step.index % len(options)
        options = options[shift:] + options[:shift]
        quiz.append(
            QuizQuestion(
                id=f"q{len(quiz) + 1}",
                step_index=step.index,
                question=(
                    f"Which key term is central to step {step.index + 1} "
                    f"(\"{step.title.split(': ', 1)[-1]}\")?"
                ),
                options=options,
                answer_index=options.index(answer),
                explanation=(
                    f"'{answer}' is one of the highest TF-IDF terms of that "
                    "step's text, so it carries the step's main idea."
                ),
            )
        )
        if len(quiz) >= 6:
            break
    return quiz


def _generic_lesson(text: str, title: str | None) -> Lesson:
    chunks = chunk_text(text)
    if not chunks:
        raise ValueError("text is too short to build a lesson from")
    terms_per_chunk = key_terms_for_chunks(chunks)
    diagrams = ["flow", "generic", "flow", "generic"]
    steps: list[Step] = []
    for i, (chunk, terms) in enumerate(zip(chunks, terms_per_chunk)):
        first_sentence = re.split(r"(?<=[.!?])\s+", chunk)[0]
        steps.append(
            Step(
                index=i,
                title=_title_from_chunk(chunk, terms, i),
                narration=chunk,
                simple_explanation=(
                    "In short: " + first_sentence
                    + (f" Remember the key terms: {', '.join(terms)}." if terms else "")
                ),
                diagram=diagrams[i % len(diagrams)],
                key_terms=terms,
                socratic_question=(
                    f"Before moving on: how would you explain "
                    f"'{terms[0]}' in your own words?" if terms else
                    "Before moving on: what is the main idea of this step?"
                ),
                board_notes=[", ".join(terms)] if terms else [],
            )
        )
    return Lesson(
        title=title or "Lesson from your text",
        source="text",
        steps=steps,
        quiz=_generic_quiz(steps),
        key_terms=overall_key_terms(text),
        estimated_minutes=max(3, len(steps) * 2),
    )


def plan_lesson(topic: str | None = None, text: str | None = None,
                use_provider: bool = True) -> Lesson:
    """Build a lesson from a topic name or from pasted text.

    When a hosted-model key is configured (see providers.py) the LLM
    writes the lesson; any provider failure falls back to the local
    planner. Locally, a recognised built-in topic wins; an unrecognised
    topic with no text still produces a short generic lesson seeded from
    the topic words so the whiteboard always has something honest to
    show, clearly labelled by its ``source``.
    """
    if use_provider and ((topic and topic.strip()) or (text and text.strip())):
        from . import providers

        if providers.status()["llm_configured"]:
            try:
                return providers.generate_lesson(topic=topic, text=text)
            except providers.ProviderError:
                pass  # fall through to the local planner
    if text and text.strip():
        return _generic_lesson(text.strip(), title=topic.strip() if topic else None)
    if topic and topic.strip():
        found = find_topic(topic)
        if found:
            return _builtin_lesson(found[1])
        seed = (
            f"{topic.strip()} is the topic of this lesson. Start by defining "
            f"the key terms of {topic.strip()} and why they matter in practice.\n\n"
            f"Next, break {topic.strip()} into its main parts and study how "
            "each part works, with one concrete example per part.\n\n"
            f"Finally, connect the parts of {topic.strip()} together, note "
            "common mistakes, and summarise the whole topic in a few lines."
        )
        lesson = _generic_lesson(seed, title=topic.strip())
        lesson.source = "text"
        return lesson
    raise ValueError("provide a 'topic' or 'text' to build a lesson")
