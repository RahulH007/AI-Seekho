from fractions import Fraction
import unittest

from app.algebra import EquationError, parse_equation
from app.tutor import coach, inspect


class AlgebraTests(unittest.TestCase):
    def test_equivalent_steps_with_decimals_and_fractions(self):
        question = parse_equation("(2x − 1) ÷ 3 = .5")
        self.assertEqual(question.solutions, ("one", Fraction(5, 4)))
        self.assertEqual(parse_equation("5/4 = x").solutions, question.solutions)
        self.assertTrue(parse_equation("5/4 = (x)").is_solved)
        self.assertFalse(parse_equation("x = 5 + x - x").is_solved)

    def test_rejects_unsupported_syntax(self):
        for line in ("x*x = 2", "2/(x-1)=4", "x/0 = 5", "x**2 = 3", "x+y = 1", "x3 = 5", "x = 2 3", "x = 3 = 3"):
            with self.subTest(line=line), self.assertRaises(EquationError):
                parse_equation(line)

    def test_distinguishes_identity_and_contradiction(self):
        self.assertEqual(parse_equation("0=0").solutions, ("all", None))
        self.assertEqual(parse_equation("5=0").solutions, ("none", None))


class TutorTests(unittest.TestCase):
    def test_flags_earliest_inequivalent_step(self):
        result = inspect("3x + 5 = 20", ["6x + 10 = 40", "6x = 50", "x = 15"])
        self.assertEqual((result["status"], result["index"]), ("repair", 1))
        self.assertIn("operation", result["hint"]["text"])

    def test_question_and_unclear_step_are_distinguished(self):
        self.assertEqual(inspect("x + y = 3", [])["index"], -1)
        self.assertEqual(inspect("x + 2 = 4", ["x = ?", "x = 5"])["index"], 0)
        self.assertEqual(inspect("x + 2 = 4", ["0 = 0"])["status"], "repair")
        self.assertEqual(inspect("x + 2 = 4", ["0 = 1"])["status"], "repair")

    def test_fast_repair_and_completion(self):
        result = coach("3x + 5 = 20", "3x = 25", "step", "3x = 15", 0)
        self.assertEqual((result["outcome"], result["status"]), ("accepted", "continue"))
        self.assertEqual(coach("3x = 15", "", "step", "x = 5", 0)["status"], "solved")
        self.assertEqual(inspect("3x + 5 = 20", ["5 = x"])["status"], "solved")
        self.assertEqual(inspect("3x + 5 = 20", ["3x = 15"])["status"], "continue")

    def test_repeated_distribution_error_moves_to_practice(self):
        previous, flagged = "−2(x − 3) = 10", "−2x − 6 = 10"
        self.assertIn("brackets", inspect(previous, [flagged])["hint"]["text"])
        first = coach(previous, flagged, "step", flagged, 0)
        self.assertEqual(first["level"], 1)
        second = coach(previous, flagged, "step", flagged, 1)
        self.assertIn("(−4) × (−2)", second["hint"]["practice"])
        self.assertEqual(coach(previous, flagged, "practice", "-8", 2)["outcome"], "practice-retry")
        practice = coach(previous, flagged, "practice", "8", 2)
        self.assertEqual((practice["outcome"], practice["level"]), ("practice-correct", 3))
        for hint in (first["hint"], second["hint"], practice["hint"]):
            self.assertNotIn("−2x + 6", str(hint))
        self.assertEqual(coach(previous, flagged, "step", "−2x + 6 = 10", 3)["status"], "continue")
