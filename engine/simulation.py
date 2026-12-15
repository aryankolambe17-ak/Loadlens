from engine.expression_parser import ExpressionValidationError, numeric_evaluate, parse_expression


def simulate(expression, variables, baseline, changes):
    parsed = parse_expression(expression, variables)
    baseline_values = {name: float(value) for name, value in baseline.items()}
    modified_values = dict(baseline_values)
    modified_values.update({name: float(value) for name, value in changes.items()})
    baseline_result = numeric_evaluate(parsed.expression, baseline_values)
    modified_result = numeric_evaluate(parsed.expression, modified_values)
    return {
        "expression": parsed.source,
        "baseline": baseline_values,
        "modified": modified_values,
        "baseline_result": baseline_result,
        "modified_result": modified_result,
        "absolute_change": modified_result - baseline_result,
        "percent_change": ((modified_result - baseline_result) / abs(baseline_result) * 100
                           if baseline_result != 0 else None),
    }

