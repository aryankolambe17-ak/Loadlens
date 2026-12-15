from flask import Blueprint, jsonify, request

from engine.expression_parser import ExpressionValidationError
from engine.optimisation import optimise
from engine.sensitivity import sensitivity_analysis
from engine.simulation import simulate


analysis_bp = Blueprint("analysis", __name__, url_prefix="/api")


def _data():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ExpressionValidationError("A JSON object is required")
    return data


@analysis_bp.post("/simulate")
def simulate_route():
    try:
        data = _data()
        return jsonify(simulate(data.get("expression"), data.get("variables"), data.get("baseline"), data.get("changes")))
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400


@analysis_bp.post("/sensitivity")
def sensitivity_route():
    try:
        data = _data()
        return jsonify(sensitivity_analysis(
            data.get("expression"),
            data.get("variables"),
            data.get("point"),
            data.get("variation", 0.1),
            data.get("seed", 42),
            data.get("samples", 1000),
        ))
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400


@analysis_bp.post("/optimise")
def optimise_route():
    try:
        data = _data()
        return jsonify(optimise(
            data.get("expression"),
            data.get("variables"),
            data.get("initial"),
            data.get("bounds"),
            data.get("constraints"),
            data.get("objective", "minimise"),
            data.get("method", "SLSQP"),
        ))
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400
