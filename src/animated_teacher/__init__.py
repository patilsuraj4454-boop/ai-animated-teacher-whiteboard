"""AI Animated Teacher & Socratic Whiteboard (honest local MVP)."""
from .models import Lesson, QuizQuestion, Step
from .planner import chunk_text, plan_lesson
from .progress import ProgressTracker
from .quiz import check_answer, grade_all
from .tfidf import key_terms_for_chunks, overall_key_terms, tokenize
from . import providers
from .topics import topic_names

__all__ = [
    "Lesson",
    "QuizQuestion",
    "Step",
    "ProgressTracker",
    "check_answer",
    "chunk_text",
    "grade_all",
    "key_terms_for_chunks",
    "overall_key_terms",
    "plan_lesson",
    "providers",
    "tokenize",
    "topic_names",
]
