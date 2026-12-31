"""Quiz checking with adaptive re-explanation.

A wrong answer does not just say "wrong": it returns the step's simpler
explanation plus a *different* mini-diagram kind than the one the step
originally used, so the learner sees the idea from another angle before
retrying. A correct answer returns the explanation and encouragement to
move on.
"""
from __future__ import annotations

from .models import Lesson

# Alternate diagram shown on a wrong answer, per original diagram kind.
ALTERNATE_DIAGRAM = {
    "neural": "flow",
    "table-split": "generic",
    "force": "generic",
    "flow": "generic",
    "generic": "flow",
}


def check_answer(lesson: Lesson, question_id: str, choice_index: int) -> dict:
    """Grade one answer and, when wrong, build the re-explain payload."""
    question = next((q for q in lesson.quiz if q.id == question_id), None)
    if question is None:
        raise ValueError(f"unknown question id: {question_id}")
    if not isinstance(choice_index, int) or isinstance(choice_index, bool):
        raise ValueError("choice_index must be an integer")
    if not 0 <= choice_index < len(question.options):
        raise ValueError("choice_index is out of range for this question")
    step = lesson.steps[question.step_index]
    correct = choice_index == question.answer_index
    result: dict = {
        "question_id": question.id,
        "correct": correct,
        "correct_index": question.answer_index,
        "explanation": question.explanation,
        "step_index": step.index,
        "step_title": step.title,
    }
    if correct:
        result["message"] = "Correct — nicely reasoned. On to the next one."
        result["re_explain"] = None
    else:
        result["message"] = (
            "Not quite. Let us look at that step again, a simpler way, "
            "then try the question once more."
        )
        result["re_explain"] = {
            "step_index": step.index,
            "title": step.title,
            "simple_explanation": step.simple_explanation,
            "narration": step.narration,
            "key_terms": list(step.key_terms),
            "socratic_question": step.socratic_question,
            # A different visual angle than the original scene.
            "diagram": ALTERNATE_DIAGRAM.get(step.diagram, "generic"),
            "original_diagram": step.diagram,
        }
    return result


def grade_all(lesson: Lesson, answers: dict[str, int]) -> dict:
    """Grade a whole set of answers; unknown ids are reported, not fatal."""
    results = []
    unknown = []
    for question_id, choice in answers.items():
        try:
            results.append(check_answer(lesson, question_id, choice))
        except ValueError:
            unknown.append(question_id)
    correct = sum(1 for r in results if r["correct"])
    total = len(lesson.quiz)
    return {
        "correct": correct,
        "total": total,
        "score_percent": round(100.0 * correct / total, 1) if total else 0.0,
        "results": results,
        "unknown_question_ids": unknown,
        "weak_steps": sorted({r["step_index"] for r in results if not r["correct"]}),
    }
