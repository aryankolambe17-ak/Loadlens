from flask import Blueprint, jsonify, render_template, request

from engine.expression_parser import ExpressionValidationError
from models.business.profit import calculate_profit
from models.household.electricity import HouseholdValidationError, calculate_household


industries_bp = Blueprint("industries_api", __name__, url_prefix="/api")
industry_ui_bp = Blueprint("industry_ui", __name__)


@industries_bp.post("/household/calculate")
def household_calculate():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    try:
        result = calculate_household(
            data.get("appliances", []),
            data.get("tariff", {}),
            data.get("fixed_charges", 0),
            data.get("other_charges", 0),
        )
        return jsonify(result)
    except (HouseholdValidationError, TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400


@industries_bp.post("/business/calculate")
def business_calculate():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    try:
        return jsonify(calculate_profit(data.get("products", []), data.get("fixed_cost", 0)))
    except (ExpressionValidationError, TypeError, ValueError) as exc:
        return jsonify({"error": str(exc)}), 400


@industry_ui_bp.get("/workspace/household")
def household_page():
    return render_template("household.html")


@industry_ui_bp.get("/workspace/business")
def business_page():
    return render_template("business.html")


@industry_ui_bp.get("/workspace/data")
def data_page():
    return render_template("data_workspace.html")
