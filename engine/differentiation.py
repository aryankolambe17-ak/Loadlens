import numpy as np
import sympy as sp

from engine.expression_parser import ExpressionValidationError, numeric_evaluate


def partial_derivatives(parsed, variable=None, order=1):
    if order < 1 or order > 5:
        raise ExpressionValidationError("Derivative order must be between 1 and 5")
    variables = parsed.variables if variable is None else (variable,)
    if variable is not None and variable not in parsed.variables:
        raise ExpressionValidationError(f"Unknown variable: {variable}")
    return {
        str(symbol): sp.diff(parsed.expression, symbol, order)
        for symbol in variables
    }


def mixed_derivatives(parsed, variable_names):
    if not variable_names:
        raise ExpressionValidationError("At least one variable is required")
    for name in variable_names:
        if name not in {str(symbol) for symbol in parsed.variables}:
            raise ExpressionValidationError(f"Unknown variable: {name}")
    expression = parsed.expression
    for name in variable_names:
        expression = sp.diff(expression, sp.Symbol(name, real=True))
    return expression


def numerical_derivative(expression, variable, point, step=1e-5):
    if step <= 0:
        raise ExpressionValidationError("Differentiation step must be positive")
    x = float(point[variable])
    plus = dict(point)
    minus = dict(point)
    plus[variable] = x + step
    minus[variable] = x - step
    return (numeric_evaluate(expression, plus) - numeric_evaluate(expression, minus)) / (2 * step)


def numerical_gradient(expression, variables, point, step=1e-5):
    return [numerical_derivative(expression, variable, point, step) for variable in variables]


def numerical_hessian(expression, variables, point, step=1e-4):
    size = len(variables)
    matrix = np.zeros((size, size))
    for i, first in enumerate(variables):
        for j, second in enumerate(variables):
            if i == j:
                plus = dict(point)
                minus = dict(point)
                plus[first] = float(point[first]) + step
                minus[first] = float(point[first]) - step
                center = numeric_evaluate(expression, point)
                matrix[i, j] = (
                    numeric_evaluate(expression, plus)
                    - 2 * center
                    + numeric_evaluate(expression, minus)
                ) / step**2
            elif i < j:
                pp = dict(point)
                pm = dict(point)
                mp = dict(point)
                mm = dict(point)
                pp[first] = float(point[first]) + step
                pp[second] = float(point[second]) + step
                pm[first] = float(point[first]) + step
                pm[second] = float(point[second]) - step
                mp[first] = float(point[first]) - step
                mp[second] = float(point[second]) + step
                mm[first] = float(point[first]) - step
                mm[second] = float(point[second]) - step
                value = (
                    numeric_evaluate(expression, pp)
                    - numeric_evaluate(expression, pm)
                    - numeric_evaluate(expression, mp)
                    + numeric_evaluate(expression, mm)
                ) / (4 * step**2)
                matrix[i, j] = value
                matrix[j, i] = value
    return matrix.tolist()

