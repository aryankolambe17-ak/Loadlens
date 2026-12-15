from flask import Blueprint, render_template, session

from database.db import get_db
from routes.auth import login_required


dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/workspace")


@dashboard_bp.get("/")
@login_required
def overview():
    projects = get_db().execute(
        "SELECT * FROM projects WHERE user_id = ? ORDER BY updated_at DESC LIMIT 6",
        (session["user_id"],),
    ).fetchall()
    return render_template("dashboard.html", projects=projects)


@dashboard_bp.get("/settings")
@login_required
def settings():
    return render_template("settings.html")


@dashboard_bp.get("/mathematics")
@login_required
def mathematics():
    return render_template("mathematical_lab.html")


@dashboard_bp.get("/simulation")
@login_required
def simulation():
    return render_template("simulation.html")


@dashboard_bp.get("/sensitivity")
@login_required
def sensitivity():
    return render_template("sensitivity.html")


@dashboard_bp.get("/optimisation")
@login_required
def optimisation():
    return render_template("optimisation.html")


@dashboard_bp.get("/scenarios")
@login_required
def scenarios():
    projects = get_db().execute(
        "SELECT id, name FROM projects WHERE user_id = ? ORDER BY updated_at DESC",
        (session["user_id"],),
    ).fetchall()
    return render_template("scenarios.html", projects=projects)


@dashboard_bp.get("/forecasting")
@login_required
def forecasting():
    return render_template("forecasting.html")


@dashboard_bp.get("/reports")
@login_required
def reports():
    projects = get_db().execute(
        "SELECT id, name FROM projects WHERE user_id = ? ORDER BY updated_at DESC",
        (session["user_id"],),
    ).fetchall()
    return render_template("reports.html", projects=projects)

