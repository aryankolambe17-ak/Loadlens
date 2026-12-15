import numpy as np
from scipy.optimize import minimize

from engine.constraints import build_constraints, constraint_report
from engine.expression_parser import ExpressionValidationError, parse_expression


def optimise(expression, variables, initial, bounds=None, constraints=None, objective="minimise", method="SLSQP"):
    parsed = parse_expression(expression, variables)
    initial_values = np.asarray([float(initial[name]) for name in variables], dtype=float)
    scipy_bounds = None
    if bounds:
        scipy_bounds = [(float(bounds[name][0]), float(bounds[name][1])) for name in variables]
        if any(low > high for low, high in scipy_bounds):
            raise ExpressionValidationError("A lower bound exceeds its upper bound")
    sign = -1 if objective == "maximise" else 1
    if objective not in {"minimise", "maximise"}:
        raise ExpressionValidationError("Objective must be minimise or maximise")

    def objective_function(values):
        substitutions = {symbol: values[index] for index, symbol in enumerate(parsed.variables)}
        return sign * float(parsed.expression.subs(substitutions))

    scipy_constraints = build_constraints(constraints, variables)
    options = {"maxiter": 1000, "ftol": 1e-9}
    if method in {"L-BFGS-B", "SLSQP"}:
        options["disp"] = False
    result = minimize(
        objective_function,
        initial_values,
        method=method,
        bounds=scipy_bounds,
        constraints=scipy_constraints,
        options=options,
    )
    final_values = [float(value) for value in result.x]
    report = constraint_report(constraints, variables, final_values)
    objective_value = sign * float(result.fun)
    return {
        "objective": parsed.source,
        "objective_type": objective,
        "initial": initial_values.tolist(),
        "final": final_values,
        "objective_value": objective_value,
        "constraints": report,
        "feasible": bool(result.success and all(item["feasible"] for item in report)),
        "solver_status": result.message,
        "success": bool(result.success),
        "iterations": int(result.nit),
        "global_optimality": "Not established: this result is local to the selected method and initial point.",
        "warnings": [] if result.success else ["The solver did not converge successfully."],
    }

