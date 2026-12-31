"""Data models for lessons, steps and quiz questions."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field


@dataclass
class Step:
    """One whiteboard scene in a lesson."""

    index: int
    title: str
    narration: str
    simple_explanation: str
    diagram: str  # neural | table-split | force | flow | generic
    key_terms: list[str] = field(default_factory=list)
    socratic_question: str = ""
    board_notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class QuizQuestion:
    """A multiple-choice check tied back to the step it tests."""

    id: str
    step_index: int
    question: str
    options: list[str]
    answer_index: int
    explanation: str

    def to_dict(self, reveal_answer: bool = False) -> dict:
        data = asdict(self)
        if not reveal_answer:
            data.pop("answer_index", None)
        return data


@dataclass
class Lesson:
    title: str
    source: str  # "builtin" or "text"
    steps: list[Step]
    quiz: list[QuizQuestion]
    key_terms: list[str] = field(default_factory=list)
    estimated_minutes: int = 5

    def to_dict(self, reveal_answers: bool = False) -> dict:
        return {
            "title": self.title,
            "source": self.source,
            "estimated_minutes": self.estimated_minutes,
            "key_terms": list(self.key_terms),
            "steps": [step.to_dict() for step in self.steps],
            "quiz": [q.to_dict(reveal_answer=reveal_answers) for q in self.quiz],
            "step_count": len(self.steps),
            "quiz_count": len(self.quiz),
        }
