import numpy as np

from engine.differentiation import partial_derivatives
from engine.expression_parser import ExpressionValidationError, numeric_evaluate, parse_expression


def sensitivity_analysis(expression, variables, point, variation=0.1, seed=42, samples=1000):
    parsed = parse_expression(expression, variables)
    point_values = {name: float(value) for name, value in point.items()}
    derivatives = partial_derivatives(parsed)
    first_order = {}
    normalized = {}
    for symbol in parsed.variables:
        name = str(symbol)
        derivative = numeric_evaluate(derivatives[name], point_values)
        first_order[name] = derivative
        normalized[name] = derivative * point_values[name] / numeric_evaluate(parsed.expression, point_values) if numeric_evaluate(parsed.expression, point_values) != 0 else None
    ranked = sorted(normalized, key=lambda name: abs(normalized[name] or 0), reverse=True)
    rng = np.random.default_rng(seed)
    outputs = []
    for _ in range(min(max(int(samples), 100), 10000)):
        sample = {
            name: point_values[name] * (1 + rng.normal(0, variation))
            for name in point_values
        }
        try:
            outputs.append(numeric_evaluate(parsed.expression, sample))
        except ExpressionValidationError:
            continue
    if not outputs:
        raise ExpressionValidationError("No valid Monte Carlo samples were generated")
    output_array = np.asarray(outputs)
    return {
        "point": point_values,
        "first_order": first_order,
        "normalized": normalized,
        "ranking": ranked,
        "monte_carlo": {
            "seed": seed,
            "samples_requested": samples,
            "samples_valid": len(outputs),
            "mean": float(output_array.mean()),
            "standard_deviation": float(output_array.std(ddof=1)) if len(output_array) > 1 else 0,
            "lower_95": float(np.quantile(output_array, 0.025)),
            "upper_95": float(np.quantile(output_array, 0.975)),
        },
        "interpretation": "Sensitivity is local to the selected operating point and depends on model assumptions.",
    }

