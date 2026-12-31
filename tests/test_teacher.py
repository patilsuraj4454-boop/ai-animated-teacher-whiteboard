import os
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))

# Tests must never touch a real provider, whatever the shell has set.
os.environ.pop("OPENAI_API_KEY", None)

from animated_teacher import (  # noqa: E402
    ProgressTracker,
    check_answer,
    chunk_text,
    grade_all,
    plan_lesson,
    tokenize,
)
from animated_teacher.tfidf import key_terms_for_chunks  # noqa: E402

SAMPLE = (ROOT / "data" / "sample_text.txt").read_text(encoding="utf-8")


class BuiltinTopicTests(unittest.TestCase):
    def test_backpropagation_lesson_shape(self):
        lesson = plan_lesson(topic="backpropagation", use_provider=False)
        self.assertEqual(lesson.source, "builtin")
        self.assertGreaterEqual(len(lesson.steps), 4)
        self.assertTrue(all(s.diagram for s in lesson.steps))
        self.assertTrue(any(s.diagram == "neural" for s in lesson.steps))
        self.assertGreaterEqual(len(lesson.quiz), 3)
        for q in lesson.quiz:
            self.assertTrue(0 <= q.answer_index < len(q.options))
            self.assertTrue(0 <= q.step_index < len(lesson.steps))

    def test_aliases_match(self):
        for query in ("DBMS normalization", "normal forms", "Newton laws",
                      "explain backprop please"):
            lesson = plan_lesson(topic=query, use_provider=False)
            self.assertEqual(lesson.source, "builtin", query)

    def test_normalization_uses_table_split_diagram(self):
        lesson = plan_lesson(topic="dbms normalization", use_provider=False)
        self.assertTrue(any(s.diagram == "table-split" for s in lesson.steps))

    def test_answers_hidden_by_default(self):
        data = plan_lesson(topic="newton's laws", use_provider=False).to_dict()
        self.assertTrue(all("answer_index" not in q for q in data["quiz"]))

    def test_unknown_topic_still_teaches_something_labelled(self):
        lesson = plan_lesson(topic="the water cycle", use_provider=False)
        self.assertEqual(lesson.source, "text")
        self.assertGreaterEqual(len(lesson.steps), 3)

    def test_no_input_raises(self):
        with self.assertRaises(ValueError):
            plan_lesson(use_provider=False)


class GenericTextTests(unittest.TestCase):
    def test_chunking_and_key_terms(self):
        chunks = chunk_text(SAMPLE)
        self.assertGreaterEqual(len(chunks), 3)
        terms = key_terms_for_chunks(chunks)
        flat = [t for group in terms for t in group]
        self.assertTrue(any("photosynthesi" in t or "chlorophyll" in t
                            or "carbon" in t for t in flat))

    def test_generic_lesson_and_quiz(self):
        lesson = plan_lesson(text=SAMPLE, use_provider=False)
        self.assertEqual(lesson.source, "text")
        self.assertTrue(lesson.key_terms)
        self.assertGreaterEqual(len(lesson.quiz), 2)
        for q in lesson.quiz:
            self.assertGreaterEqual(len(q.options), 3)
            self.assertEqual(len(set(q.options)), len(q.options))

    def test_tokenize_folds_plurals_and_drops_stopwords(self):
        tokens = tokenize("The plants and the leaves are green")
        self.assertIn("plant", tokens)
        self.assertNotIn("the", tokens)


class QuizAndProgressTests(unittest.TestCase):
    def setUp(self):
        self.lesson = plan_lesson(topic="backpropagation", use_provider=False)

    def test_correct_answer(self):
        q = self.lesson.quiz[0]
        result = check_answer(self.lesson, q.id, q.answer_index)
        self.assertTrue(result["correct"])
        self.assertIsNone(result["re_explain"])

    def test_wrong_answer_reexplains_differently(self):
        q = self.lesson.quiz[0]
        wrong = (q.answer_index + 1) % len(q.options)
        result = check_answer(self.lesson, q.id, wrong)
        self.assertFalse(result["correct"])
        re_explain = result["re_explain"]
        self.assertTrue(re_explain["simple_explanation"])
        self.assertNotEqual(re_explain["diagram"], re_explain["original_diagram"])
        self.assertEqual(re_explain["step_index"], q.step_index)

    def test_invalid_question_and_choice(self):
        with self.assertRaises(ValueError):
            check_answer(self.lesson, "nope", 0)
        with self.assertRaises(ValueError):
            check_answer(self.lesson, self.lesson.quiz[0].id, 99)

    def test_grade_all_reports_weak_steps(self):
        answers = {q.id: q.answer_index for q in self.lesson.quiz}
        first = self.lesson.quiz[0]
        answers[first.id] = (first.answer_index + 1) % len(first.options)
        graded = grade_all(self.lesson, answers)
        self.assertEqual(graded["correct"], len(self.lesson.quiz) - 1)
        self.assertIn(first.step_index, graded["weak_steps"])

    def test_progress_tracker(self):
        tracker = ProgressTracker(step_count=4, quiz_count=2)
        tracker.view_step(0)
        tracker.record_answer("q1", correct=False, step_index=0)
        summary = tracker.record_answer("q1", correct=True, step_index=0)
        self.assertEqual(summary["steps_viewed"], 1)
        self.assertEqual(summary["quiz_solved"], 1)
        self.assertEqual(summary["attempts"]["q1"], 2)
        self.assertFalse(summary["finished"])
        with self.assertRaises(ValueError):
            tracker.view_step(9)


class AppPayloadTests(unittest.TestCase):
    def test_lesson_and_quiz_check_payloads(self):
        import app

        data = app.lesson_payload({"topic": "dbms normalization"})
        self.assertIn("lesson_id", data)
        question = data["quiz"][0]
        result = app.quiz_check_payload(
            {"lesson_id": data["lesson_id"], "question_id": question["id"],
             "choice_index": 0}
        )
        self.assertIn("correct", result)

    def test_validation_errors(self):
        import app

        with self.assertRaises(ValueError):
            app.lesson_payload({})
        with self.assertRaises(ValueError):
            app.lesson_payload({"text": "x" * (app.MAX_TEXT_CHARS + 1)})
        with self.assertRaises(ValueError):
            app.quiz_check_payload({"topic": "backpropagation"})


if __name__ == "__main__":
    unittest.main()
