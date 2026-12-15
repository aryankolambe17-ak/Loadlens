import json

from flask import Blueprint, jsonify, request, session

from database.db import get_db
from routes.auth import login_required


scenarios_bp = Blueprint("scenarios", __name__, url_prefix="/api/scenarios")


def _project_owned(project_id):
    return get_db().execute(
        "SELECT id FROM projects WHERE id = ? AND user_id = ?",
        (project_id, session["user_id"]),
    ).fetchone()


@scenarios_bp.post("")
@login_required
def create():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify({"error": "A JSON object is required"}), 400
    project_id = data.get("project_id")
    name = str(data.get("name", "")).strip()
    if not project_id or not name:
        return jsonify({"error": "Project and scenario name are required"}), 400
    if not _project_owned(project_id):
        return jsonify({"error": "Project not found"}), 404
    db = get_db()
    cursor = db.execute(
        "INSERT INTO scenarios (project_id, name, inputs_json, outputs_json) VALUES (?, ?, ?, ?)",
        (project_id, name, json.dumps(data.get("inputs", {})), json.dumps(data.get("outputs", {}))),
    )
    db.commit()
    return jsonify({"id": cursor.lastrowid, "name": name}), 201


@scenarios_bp.get("")
@login_required
def list_scenarios():
    project_id = request.args.get("project_id", type=int)
    if not project_id or not _project_owned(project_id):
        return jsonify({"error": "Project not found"}), 404
    rows = get_db().execute(
        "SELECT * FROM scenarios WHERE project_id = ? ORDER BY created_at DESC",
        (project_id,),
    ).fetchall()
    return jsonify([{
        "id": row["id"],
        "name": row["name"],
        "inputs": json.loads(row["inputs_json"]),
        "outputs": json.loads(row["outputs_json"]),
    } for row in rows])
