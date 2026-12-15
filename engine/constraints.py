import numpy as np

from engine.expression_parser import ExpressionValidationError, parse_expression


def build_constraints(definitions, variables):
    constraints = []
    variable_indexes = {name: index for index, name in enumerate(variables)}
    for definition in definitions or []:
        if not isinstance(definition, dict) or not definition.get("expression"):
            raise ExpressionValidationError("Each constraint requires an expression")
        kind = definition.get("type", "inequality")
        parsed = parse_expression(definition["expression"], variables)
        if kind == "equality":
            constraints.append({
                "type": "eq",
                "fun": lambda values, expression=parsed.expression, indexes=variable_indexes: float(expression.subs({
                    symbol: values[indexes[str(symbol)]] for symbol in expression.free_symbols
                })),
            })
        elif kind == "inequality":
            direction = definition.get("direction", "less_equal")
            if direction not in {"less_equal", "greater_equal"}:
                raise ExpressionValidationError("Inequality direction must be less_equal or greater_equal")
            sign = 1 if direction == "less_equal" else -1
            constraints.append({
                "type": "ineq",
                "fun": lambda values, expression=parsed.expression, sign=sign, indexes=variable_indexes: sign * float(expression.subs({
                    symbol: values[indexes[str(symbol)]] for symbol in expression.free_symbols
                })),
            })
        else:
            raise ExpressionValidationError("Constraint type must be equality or inequality")
    return constraints


def constraint_report(definitions, variables, values):
    report = []
    variable_indexes = {name: index for index, name in enumerate(variables)}
    for definition in definitions or []:
        parsed = parse_expression(definition["expression"], variables)
        substitutions = {symbol: values[variable_indexes[str(symbol)]] for symbol in parsed.expression.free_symbols}
        residual = float(parsed.expression.subs(substitutions))
        kind = definition.get("type", "inequality")
        direction = definition.get("direction", "less_equal")
        if kind == "equality":
            feasible = abs(residual) <= 1e-7
        elif direction == "greater_equal":
            feasible = residual >= -1e-7
        else:
            feasible = residual <= 1e-7
        report.append({
            "expression": definition["expression"],
            "type": kind,
            "residual": residual,
            "feasible": feasible,
        })
    return report

