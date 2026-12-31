"""Command-line demo: print a lesson plan and its quiz."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .planner import plan_lesson
from .topics import topic_names


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Animated teacher lesson planner")
    parser.add_argument("--topic", default="backpropagation",
                        help=f"built-in topic, e.g. {', '.join(topic_names())}")
    parser.add_argument("--text-file", help="build a lesson from a text file instead")
    args = parser.parse_args(argv)
    text = Path(args.text_file).read_text(encoding="utf-8") if args.text_file else None
    lesson = plan_lesson(topic=None if text else args.topic, text=text)
    print(f"# {lesson.title}  ({lesson.source}, ~{lesson.estimated_minutes} min)")
    print("Key terms:", ", ".join(lesson.key_terms))
    for step in lesson.steps:
        print(f"\n[{step.index + 1}] {step.title}  <{step.diagram}>")
        print(step.narration)
        print("Socratic:", step.socratic_question)
    print("\nQuiz:")
    for question in lesson.quiz:
        print(f"- {question.question}")
        for i, option in enumerate(question.options):
            mark = "*" if i == question.answer_index else " "
            print(f"   {mark} {option}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
