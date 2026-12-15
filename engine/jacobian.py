import sympy as sp

from engine.expression_parser import ExpressionValidationError


def jacobian(expressions, variables):
    if not expressions:
        raise ExpressionValidationError("At least one output function is required")
    if not variables:
        raise ExpressionValidationError("At least one variable is required")
    return sp.Matrix(expressions).jacobian(variables)

