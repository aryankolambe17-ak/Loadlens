import sympy as sp

from engine.expression_parser import ExpressionValidationError


def gradient(parsed):
    if not parsed.variables:
        raise ExpressionValidationError("A gradient requires at least one variable")
    return [sp.diff(parsed.expression, variable) for variable in parsed.variables]


def gradient_at(parsed, values):
    symbolic = gradient(parsed)
    return [float(sp.N(component.subs(values))) for component in symbolic]

