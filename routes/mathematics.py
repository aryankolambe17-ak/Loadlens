from flask import Blueprint, jsonify, request

from engine.differentiation import (
    mixed_derivatives,
    numerical_gradient,
    numerical_hessian,
    partial_derivatives,
)
from engine.expression_parser import ExpressionValidationError, parse_expression
from engine.expression_parser import numeric_evaluate
from engine.gradient import gradient
from engine.hessian import hessian
from engine.jacobian import jacobian
from engine.validation import validate_model


mathematics_bp = Blueprint("mathematics", __name__, url_prefix="/api/math")


def _payload():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ExpressionValidationError("A JSON object is required")
    return data


def _format_expression(expression):
    return str(expression)


def _format_matrix(matrix):
    return [[str(item) for item in row] for row in matrix.tolist()]


def _api_error(error):
    return jsonify({"error": str(error)}), 400


@mathematics_bp.post("/validate")
def validate():
    try:
        data = _payload()
        return jsonify(validate_model(
            data.get("expression"),
            data.get("variables"),
            data.get("bounds"),
            data.get("constraints"),
        ))
    except ExpressionValidationError as exc:
        return _api_error(exc)


@mathematics_bp.post("/differentiate")
def differentiate():
    try:
        data = _payload()
        parsed = parse_expression(data.get("expression"), data.get("variables"))
        variable = data.get("variable")
        order = int(data.get("order", 1))
        derivatives = partial_derivatives(parsed, variable, order)
        point = data.get("point") or {}
        if point:
            substitutions = {
                symbol: float(point[str(symbol)])
                for symbol in parsed.variables
                if str(symbol) in point
            }
            numeric = {
                name: float(expression.subs(substitutions))
                for name, expression in derivatives.items()
            }
        else:
            numeric = None
        return jsonify({
            "expression": parsed.source,
            "variables": [str(symbol) for symbol in parsed.variables],
            "derivatives": {name: _format_expression(value) for name, value in derivatives.items()},
            "numeric": numeric,
            "domain": "Real-valued variables and principal real domains.",
        })
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return _api_error(exc)


@mathematics_bp.post("/gradient")
def gradient_route():
    try:
        data = _payload()
        parsed = parse_expression(data.get("expression"), data.get("variables"))
        symbolic = gradient(parsed)
        point = data.get("point")
        numeric = None
        if point:
            substitutions = {
                symbol: float(point[str(symbol)])
                for symbol in parsed.variables
                if str(symbol) in point
            }
            numeric = [float(item.subs(substitutions)) for item in symbolic]
        return jsonify({
            "expression": parsed.source,
            "variables": [str(symbol) for symbol in parsed.variables],
            "symbolic": [_format_expression(item) for item in symbolic],
            "numeric": numeric,
            "magnitude": (sum(value**2 for value in numeric) ** 0.5 if numeric else None),
        })
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return _api_error(exc)


@mathematics_bp.post("/hessian")
def hessian_route():
    try:
        data = _payload()
        parsed = parse_expression(data.get("expression"), data.get("variables"))
        matrix = hessian(parsed)
        point = data.get("point")
        numeric = None
        if point:
            substitutions = {
                symbol: float(point[str(symbol)])
                for symbol in parsed.variables
                if str(symbol) in point
            }
            numeric = [[float(item.subs(substitutions)) for item in row] for row in matrix.tolist()]
        return jsonify({
            "expression": parsed.source,
            "variables": [str(symbol) for symbol in parsed.variables],
            "symbolic": _format_matrix(matrix),
            "numeric": numeric,
        })
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return _api_error(exc)


@mathematics_bp.post("/jacobian")
def jacobian_route():
    try:
        data = _payload()
        variable_names = data.get("variables")
        expressions = [parse_expression(item, variable_names).expression for item in data.get("outputs", [])]
        symbols = [parse_expression(data.get("outputs", ["0"])[0], variable_names).variables]
        matrix = jacobian(expressions, symbols[0])
        return jsonify({
            "outputs": data.get("outputs"),
            "variables": variable_names,
            "symbolic": _format_matrix(matrix),
        })
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return _api_error(exc)


@mathematics_bp.post("/mixed")
def mixed():
    try:
        data = _payload()
        parsed = parse_expression(data.get("expression"), data.get("variables"))
        result = mixed_derivatives(parsed, data.get("variables_for_derivative", []))
        return jsonify({"expression": parsed.source, "result": _format_expression(result)})
    except ExpressionValidationError as exc:
        return _api_error(exc)


@mathematics_bp.post("/numerical")
def numerical():
    try:
        data = _payload()
        parsed = parse_expression(data.get("expression"), data.get("variables"))
        point = {name: float(value) for name, value in data.get("point", {}).items()}
        method = data.get("method", "gradient")
        if method == "gradient":
            result = numerical_gradient(parsed.expression, [str(item) for item in parsed.variables], point)
        elif method == "hessian":
            result = numerical_hessian(parsed.expression, [str(item) for item in parsed.variables], point)
        else:
            raise ExpressionValidationError("Unsupported numerical method")
        return jsonify({"method": method, "point": point, "result": result})
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return _api_error(exc)


@mathematics_bp.post("/surface")
def surface():
    try:
        data = _payload()
        parsed = parse_expression(data.get("expression"), data.get("variables"))
        if len(parsed.variables) != 2:
            raise ExpressionValidationError("A surface requires exactly two variables")
        ranges = data.get("ranges", {})
        x_values = [float(ranges.get(str(parsed.variables[0]), [-3, 3])[0]),
                    float(ranges.get(str(parsed.variables[0]), [-3, 3])[1])]
        y_values = [float(ranges.get(str(parsed.variables[1]), [-3, 3])[0]),
                    float(ranges.get(str(parsed.variables[1]), [-3, 3])[1])]
        grid_size = min(max(int(data.get("grid_size", 31)), 8), 50)
        x = [x_values[0] + (x_values[1] - x_values[0]) * i / (grid_size - 1) for i in range(grid_size)]
        y = [y_values[0] + (y_values[1] - y_values[0]) * i / (grid_size - 1) for i in range(grid_size)]
        z = [[numeric_evaluate(parsed.expression, {str(parsed.variables[0]): x_value,
                                                   str(parsed.variables[1]): y_value})
              for y_value in y] for x_value in x]
        return jsonify({"x": x, "y": y, "z": z, "variables": [str(item) for item in parsed.variables]})
    except (ExpressionValidationError, TypeError, ValueError, IndexError) as exc:
        return _api_error(exc)
