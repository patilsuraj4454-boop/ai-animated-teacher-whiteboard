"""In-memory learner progress tracking for one lesson session."""
from __future__ import annotations


class ProgressTracker:
    """Tracks steps viewed, quiz attempts and mastery per step.

    State lives in memory for the session (the dashboard mirrors it in
    the page); durable multi-user storage is a production concern, not
    something this MVP fakes.
    """

    def __init__(self, step_count: int, quiz_count: int) -> None:
        if step_count <= 0:
            raise ValueError("step_count must be positive")
        self.step_count = step_count
        self.quiz_count = quiz_count
        self.viewed_steps: set[int] = set()
        self.attempts: dict[str, int] = {}
        self.solved: set[str] = set()
        self.re_explains: dict[int, int] = {}

    def view_step(self, index: int) -> dict:
        if not 0 <= index < self.step_count:
            raise ValueError("step index out of range")
        self.viewed_steps.add(index)
        return self.summary()

    def record_answer(self, question_id: str, correct: bool, step_index: int) -> dict:
        self.attempts[question_id] = self.attempts.get(question_id, 0) + 1
        if correct:
            self.solved.add(question_id)
        else:
            self.re_explains[step_index] = self.re_explains.get(step_index, 0) + 1
        return self.summary()

    def summary(self) -> dict:
        steps_done = len(self.viewed_steps)
        quiz_done = len(self.solved)
        total_units = self.step_count + self.quiz_count
        done_units = steps_done + quiz_done
        return {
            "steps_viewed": steps_done,
            "step_count": self.step_count,
            "quiz_solved": quiz_done,
            "quiz_count": self.quiz_count,
            "attempts": dict(self.attempts),
            "re_explains_by_step": {str(k): v for k, v in self.re_explains.items()},
            "percent_complete": (
                round(100.0 * done_units / total_units, 1) if total_units else 0.0
            ),
            "finished": steps_done == self.step_count and quiz_done == self.quiz_count,
        }
