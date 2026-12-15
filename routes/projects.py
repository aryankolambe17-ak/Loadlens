from flask import Blueprint, flash, jsonify, redirect, render_template, request, session, url_for

from database.db import get_db
from routes.auth import login_required


projects_bp = Blueprint("projects", __name__, url_prefix="/workspace/projects")


@projects_bp.get("/")
@login_required
def library():
    projects = get_db().execute(
        "SELECT * FROM projects WHERE user_id = ? ORDER BY updated_at DESC",
        (session["user_id"],),
    ).fetchall()
    return render_template("project_library.html", projects=projects)


@projects_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        industry = request.form.get("industry", "").strip()
        problem_type = request.form.get("problem_type", "").strip()
        description = request.form.get("description", "").strip()
        if not name or not industry or not problem_type:
            flash("Name, industry, and problem type are required.", "error")
        else:
            db = get_db()
            cursor = db.execute(
                """INSERT INTO projects
                   (user_id, name, industry, problem_type, description)
                   VALUES (?, ?, ?, ?, ?)""",
                (session["user_id"], name, industry, problem_type, description),
            )
            db.commit()
            flash("Project created.", "success")
            return redirect(url_for("projects.detail", project_id=cursor.lastrowid))
    return render_template("problem_builder.html")


@projects_bp.get("/<int:project_id>")
@login_required
def detail(project_id):
    project = get_db().execute(
        "SELECT * FROM projects WHERE id = ? AND user_id = ?",
        (project_id, session["user_id"]),
    ).fetchone()
    if project is None:
        return render_template("error.html", title="Project not found", message="This project does not exist or is not available to your account."), 404
    return render_template("project_detail.html", project=project)


@projects_bp.post("/<int:project_id>/delete")
@login_required
def delete(project_id):
    db = get_db()
    result = db.execute(
        "DELETE FROM projects WHERE id = ? AND user_id = ?",
        (project_id, session["user_id"]),
    )
    db.commit()
    if result.rowcount == 0:
        return jsonify({"error": "Project not found"}), 404
    flash("Project deleted.", "success")
    return redirect(url_for("projects.library"))


@projects_bp.route("/<int:project_id>/edit", methods=["GET", "POST"])
@login_required
def edit(project_id):
    db = get_db()
    project = db.execute(
        "SELECT * FROM projects WHERE id = ? AND user_id = ?",
        (project_id, session["user_id"]),
    ).fetchone()
    if project is None:
        return render_template("error.html", title="Project not found",
                               message="This project does not exist or is not available to your account."), 404
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        industry = request.form.get("industry", "").strip()
        problem_type = request.form.get("problem_type", "").strip()
        description = request.form.get("description", "").strip()
        if not name or not industry or not problem_type:
            flash("Name, industry, and problem type are required.", "error")
        else:
            db.execute(
                """UPDATE projects SET name = ?, industry = ?, problem_type = ?,
                   description = ?, updated_at = CURRENT_TIMESTAMP
                   WHERE id = ? AND user_id = ?""",
                (name, industry, problem_type, description, project_id, session["user_id"]),
            )
            db.commit()
            flash("Project updated.", "success")
            return redirect(url_for("projects.detail", project_id=project_id))
    return render_template("project_edit.html", project=project)


@projects_bp.post("/<int:project_id>/duplicate")
@login_required
def duplicate(project_id):
    db = get_db()
    project = db.execute(
        "SELECT * FROM projects WHERE id = ? AND user_id = ?",
        (project_id, session["user_id"]),
    ).fetchone()
    if project is None:
        return jsonify({"error": "Project not found"}), 404
    cursor = db.execute(
        """INSERT INTO projects
           (user_id, name, industry, problem_type, description, model_json)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (session["user_id"], f"{project['name']} (copy)", project["industry"],
         project["problem_type"], project["description"], project["model_json"]),
    )
    db.commit()
    flash("Project duplicated.", "success")
    return redirect(url_for("projects.detail", project_id=cursor.lastrowid))

