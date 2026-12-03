"""Evaluate a restricted grammar for one-variable linear equations."""

import ast
import re
from dataclasses import dataclass
from fractions import Fraction


MAX_EQUATION_LENGTH = 180
VARIABLE = re.compile(r"[a-zA-Z]")
NUMBER = re.compile(r"(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
TOKEN = re.compile(r"[0-9]+(?:\.[0-9]*)?|\.[0-9]+|[a-zA-Z]+|[+*/()-]")
SYMBOLS = str.maketrans({"−": "-", "–": "-", "×": "*", "÷": "/", "·": "*"})


class EquationError(ValueError):
    """An equation could not be interpreted within the supported scope."""


@dataclass(frozen=True)
class Linear:
    coefficient: Fraction = Fraction(0)
    constant: Fraction = Fraction(0)

    def __add__(self, other):
        return Linear(self.coefficient + other.coefficient, self.constant + other.constant)

    def scale(self, factor):
        return Linear(self.coefficient * factor, self.constant * factor)


@dataclass(frozen=True)
class Equation:
    variable: str | None
    left: Linear
    right: Linear
    left_text: str
    right_text: str

    @property
    def solutions(self):
        difference = self.left + self.right.scale(-1)
        if difference.coefficient:
            return ("one", -difference.constant / difference.coefficient)
        return ("none" if difference.constant else "all", None)

    @property
    def is_solved(self):
        variable = self.variable
        if variable is None:
            return False
        return (
            self.left_text.strip("()") == variable and variable not in self.right_text
            or self.right_text.strip("()") == variable and variable not in self.left_text
        )


def _expression(text):
    parts = []
    names = set()
    previous = ""
    position = 0
    for token_match in TOKEN.finditer(text):
        if text[position:token_match.start()].strip():
            raise EquationError("Use numbers, one letter, and the operations +, −, ×, and ÷.")
        position = token_match.end()
        token = token_match.group()
        number = NUMBER.fullmatch(token)
        if number and (NUMBER.fullmatch(previous) or previous.isalpha()):
            raise EquationError("Put an operation before the second term.")
        if token.isalpha():
            if len(token) != 1:
                raise EquationError("Use a single letter for the variable.")
            names.add(token)
        if previous and (previous == ")" or previous.isalnum() or NUMBER.fullmatch(previous)):
            if token == "(" or token.isalpha() or (previous == ")" and number):
                parts.append("*")
        if number:
            # Normalize leading zeroes without converting the number to a float.
            whole, dot, decimal = token.partition(".")
            token = (whole.lstrip("0") or "0") + dot + decimal
        parts.append(token)
        previous = token

    if not parts or text[position:].strip():
        raise EquationError("Write a supported expression on each side of the equals sign.")
    source = "".join(parts)
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as error:
        raise EquationError("Check the signs, operations, and brackets in this line.") from error
    return source, tree.body, names


def _linear(node, source):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float):
        return Linear(constant=Fraction(ast.get_source_segment(source, node)))
    if isinstance(node, ast.Name):
        return Linear(coefficient=Fraction(1))
    if isinstance(node, ast.UnaryOp):
        if isinstance(node.op, (ast.UAdd, ast.USub)):
            return _linear(node.operand, source).scale(-1 if isinstance(node.op, ast.USub) else 1)
    if isinstance(node, ast.BinOp):
        left = _linear(node.left, source)
        right = _linear(node.right, source)
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left + right.scale(-1)
        if isinstance(node.op, ast.Mult) and not (left.coefficient and right.coefficient):
            return right.scale(left.constant) if not left.coefficient else left.scale(right.constant)
        if isinstance(node.op, ast.Div) and not right.coefficient:
            if not right.constant:
                raise EquationError("Check this line for division by zero.")
            return left.scale(1 / right.constant)
    raise EquationError("Use linear expressions. Variable denominators and powers are outside this tutor's scope.")


def parse_equation(text, expected_variable=None):
    if not isinstance(text, str) or len(text) > MAX_EQUATION_LENGTH or text.count("=") != 1:
        raise EquationError("Enter one equation per line, with exactly one equals sign.")
    left, right = text.translate(SYMBOLS).split("=")
    left_source, left_tree, left_names = _expression(left)
    right_source, right_tree, right_names = _expression(right)
    names = left_names | right_names
    if len(names) > 1:
        raise EquationError("This tutor supports one variable per problem.")
    variable = next(iter(names), None)
    if expected_variable and variable and variable != expected_variable:
        raise EquationError(f"Keep using {expected_variable} as the variable in this problem.")
    return Equation(variable, _linear(left_tree, left_source), _linear(right_tree, right_source), left_source, right_source)
