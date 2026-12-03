"""Check steps and choose prompts grounded in the student's written work."""

import re
from fractions import Fraction

from app.algebra import EquationError, parse_equation


DISTRIBUTION = (
    "Which terms inside the brackets does the outside factor multiply?",
    "Write the sign of each product on its own. What happens when both factors are negative?",
    "Now use the same sign rule on each product in your notebook line. Rewrite the equation with those signs.",
)
BALANCE = (
    "Which operation would undo the constant term on the left?",
    "Picture a balance scale. Apply that operation to the left, then apply it to the right as well.",
    "Back at your equation, write the operation on both sides before simplifying either side.",
)
GENERAL = (
    "What operation did you use between these two lines? Check how it changes each side.",
    "Make just one change at a time. Show the operation on both sides, or simplify one expression in place.",
    "Return to the last valid equation. Write your next move before simplifying, then check each side separately.",
)

PRACTICE = {
    "distribution": ("What is (−4) × (−2)?", Fraction(8)),
    "balance": ("To remove +7 from one side of an equation, how much should you add to both sides?", Fraction(-7)),
    "general": ("If you subtract 3 from both sides of 8 = 8, what number is left on each side?", Fraction(5)),
}


def error_type(previous, current):
    if (re.fullmatch(r"-\d+\*\([a-zA-Z]-\d+\)", previous.left_text)
            and "(" not in current.left_text and previous.right == current.right
            and previous.left.coefficient == current.left.coefficient
            and previous.left.constant == -current.left.constant):
        return "distribution"
    if (previous.left.coefficient == current.left.coefficient and previous.left.constant
            and not current.left.constant and not previous.right.coefficient and not current.right.coefficient):
        return "balance"
    return "general"


def hint_for(kind, level):
    prompts = {"distribution": DISTRIBUTION, "balance": BALANCE, "general": GENERAL}[kind]
    if level == 2:
        return {"text": "Try the same idea on a smaller problem, then return to your equation.",
                "practice": PRACTICE[kind][0]}
    return {"text": prompts[min(level, 2)]}


def continuation(equation):
    if equation.is_solved:
        return {"status": "solved", "hint": {"text": "You isolated the variable and kept the equation equivalent."}}
    if equation.left.coefficient and not equation.left.constant and not equation.right.coefficient:
        text = "What can you divide both sides by to leave the variable on its own?"
    else:
        text = "What is one move you can make to get the variable on its own?"
    return {"status": "continue", "hint": {"text": text}}


def inspect(question, steps):
    try:
        previous = parse_equation(question)
        if previous.solutions[0] != "one":
            raise EquationError("Start with a linear equation that has exactly one solution.")
    except EquationError as error:
        return {"status": "clarify", "index": -1, "message": str(error)}
    variable = previous.variable
    for index, step in enumerate(steps):
        try:
            current = parse_equation(step, variable)
        except EquationError as error:
            return {"status": "clarify", "index": index, "message": str(error)}
        if previous.solutions != current.solutions:
            return {"status": "repair", "index": index,
                    "hint": hint_for(error_type(previous, current), 0)}
        previous = current
    return continuation(previous)


def coach(previous_line, flagged_line, action, entry, level):
    previous = parse_equation(previous_line)
    if previous.solutions[0] != "one":
        raise EquationError("Start from a valid step with one solution.")
    flagged = parse_equation(flagged_line, previous.variable) if flagged_line else None
    kind = error_type(previous, flagged) if flagged else "general"

    if action == "practice":
        if level != 2:
            raise ValueError("Open the practice question before submitting an answer.")
        try:
            correct = Fraction(entry.replace("−", "-").strip()) == PRACTICE[kind][1]
        except (ValueError, ZeroDivisionError):
            correct = False
        if correct:
            return {"outcome": "practice-correct", "level": 3, "hint": hint_for(kind, 3)}
        hint = hint_for(kind, 2)
        hint["text"] = {
            "distribution": "Two negative factors give a positive product. Multiply their magnitudes and try again.",
            "balance": "Think of the number that adds to +7 to give zero. Enter it with its sign.",
            "general": "Start at 8 and count three places back. Enter the number you land on.",
        }[kind]
        return {"outcome": "practice-retry", "level": 2, "hint": hint}

    if action == "step":
        try:
            candidate = parse_equation(entry, previous.variable)
        except EquationError as error:
            return {"outcome": "clarify", "message": str(error)}
        if (candidate.left_text, candidate.right_text) == (previous.left_text, previous.right_text):
            return {"outcome": "clarify", "message": "That repeats the previous line. Show the next operation."}
        if candidate.solutions == previous.solutions:
            return {"outcome": "accepted", **continuation(candidate)}

    next_level = min(level + 1, 3)
    return {"outcome": "retry", "level": next_level, "hint": hint_for(kind, next_level)}
