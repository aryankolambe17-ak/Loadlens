import json
import uuid
from pathlib import Path

import pandas as pd
from flask import Blueprint, current_app, jsonify, request, send_file, session
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from database.db import get_db
from routes.auth import login_required


reports_bp = Blueprint("reports", __name__, url_prefix="/api/reports")


def _owned_project(project_id):
    return get_db().execute(
        "SELECT * FROM projects WHERE id = ? AND user_id = ?",
        (project_id, session["user_id"]),
    ).fetchone()


def _report_path(filename):
    return Path(current_app.config["EXPORT_FOLDER"]) / filename


@reports_bp.post("/generate")
@login_required
def generate():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    project = _owned_project(data.get("project_id"))
    if project is None:
        return jsonify({"error": "Project not found"}), 404
    filename = f"{uuid.uuid4().hex}_loadlens_report.pdf"
    path = _report_path(filename)
    styles = getSampleStyleSheet()
    document = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=2 * cm, leftMargin=2 * cm)
    story = [
        Paragraph("LOADLENS Mathematical Analysis Report", styles["Title"]),
        Spacer(1, 0.4 * cm),
        Paragraph(project["name"], styles["Heading1"]),
        Paragraph(f"<b>Industry:</b> {project['industry']}", styles["BodyText"]),
        Paragraph(f"<b>Problem:</b> {project['problem_type']}", styles["BodyText"]),
        Spacer(1, 0.5 * cm),
        Paragraph("Problem statement", styles["Heading2"]),
        Paragraph(project["description"] or "No problem statement provided.", styles["BodyText"]),
        Paragraph("Mathematical model", styles["Heading2"]),
        Paragraph(project["model_json"], styles["Code"]),
        Paragraph("Analysis summary", styles["Heading2"]),
    ]
    analysis = data.get("analysis", {})
    rows = [["Item", "Value"]]
    rows.extend([[str(key), str(value)] for key, value in analysis.items()])
    table = Table(rows, colWidths=[5 * cm, 10 * cm])
    table.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), "#17243A"),
                               ("TEXTCOLOR", (0, 0), (-1, 0), "#FFFFFF"),
                               ("GRID", (0, 0), (-1, -1), 0.5, "#9BA9BD"),
                               ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold")]))
    story.extend([table, Spacer(1, 0.6 * cm),
                  Paragraph("Limitations", styles["Heading2"]),
                  Paragraph("This report records the model and supplied analysis. Results depend on input quality, assumptions and the selected numerical method. Local optimisation results are not proof of global optimality.", styles["BodyText"])])
    document.build(story)
    get_db().execute(
        "INSERT INTO reports (user_id, project_id, name, format, file_name) VALUES (?, ?, ?, ?, ?)",
        (session["user_id"], project["id"], f"{project['name']} analysis", "pdf", filename),
    )
    get_db().commit()
    return send_file(path, as_attachment=True, download_name=f"{project['name']}_loadlens_report.pdf")


@reports_bp.post("/export")
@login_required
def export():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    project = _owned_project(data.get("project_id"))
    if project is None:
        return jsonify({"error": "Project not found"}), 404
    rows = data.get("rows")
    if not isinstance(rows, list) or not rows:
        return jsonify({"error": "At least one export row is required"}), 400
    format_name = data.get("format", "csv")
    filename = f"{uuid.uuid4().hex}_loadlens_export.{format_name}"
    path = _report_path(filename)
    frame = pd.DataFrame(rows)
    if format_name == "xlsx":
        frame.to_excel(path, index=False)
        mime = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    elif format_name == "csv":
        frame.to_csv(path, index=False)
        mime = "text/csv"
    else:
        return jsonify({"error": "Export format must be csv or xlsx"}), 400
    return send_file(path, as_attachment=True, download_name=filename, mimetype=mime)
