from flask import Blueprint, jsonify, request

from engine.expression_parser import ExpressionValidationError
from engine.forecasting import forecast


forecasting_bp = Blueprint("forecasting", __name__, url_prefix="/api")


@forecasting_bp.post("/forecast")
def forecast_route():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    try:
        return jsonify(forecast(data.get("values"), data.get("horizon", 5), data.get("method", "linear")))
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400

