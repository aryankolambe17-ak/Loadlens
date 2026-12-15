from engine.expression_parser import ExpressionValidationError, parse_expression


def validate_model(expression, variables, bounds=None, constraints=None):
    parsed = parse_expression(expression, variables)
    if not parsed.variables:
        raise ExpressionValidationError("The model must contain at least one variable")
    if bounds:
        names = {str(symbol) for symbol in parsed.variables}
        if set(bounds) - names:
            raise ExpressionValidationError("A bound references an unknown variable")
        for name, limits in bounds.items():
            minimum, maximum = limits
            if minimum > maximum:
                raise ExpressionValidationError(f"Invalid bounds for {name}")
    if constraints is not None and not isinstance(constraints, list):
        raise ExpressionValidationError("Constraints must be a list")
    return {
        "valid": True,
        "expression": str(parsed.expression),
        "variables": [str(symbol) for symbol in parsed.variables],
        "assumptions": "All variables are real; functions use their principal real-valued domains.",
    }

