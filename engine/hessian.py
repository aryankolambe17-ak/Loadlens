import sympy as sp

from engine.expression_parser import ExpressionValidationError


def hessian(parsed):
    if not parsed.variables:
        raise ExpressionValidationError("A Hessian requires at least one variable")
    return sp.hessian(parsed.expression, parsed.variables)


def classify_critical_point(matrix):
    eigenvalues = matrix.eigenvals()
    values = [float(sp.N(value)) for value in eigenvalues]
    tolerance = 1e-9
    if all(value > tolerance for value in values):
        return "local minimum"
    if all(value < -tolerance for value in values):
        return "local maximum"
    if any(value > tolerance for value in values) and any(value < -tolerance for value in values):
        return "saddle point"
    return "inconclusive or degenerate"

