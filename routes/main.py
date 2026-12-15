from flask import Blueprint, flash, redirect, render_template, request, url_for


main_bp = Blueprint("main", __name__)


@main_bp.get("/")
def index():
    return render_template("index.html")


@main_bp.get("/about")
def about():
    return render_template("about.html")


@main_bp.get("/industries")
def industries():
    return render_template("industries.html")


@main_bp.get("/foundation")
def foundation():
    return render_template("foundation.html")


@main_bp.get("/docs")
def docs():
    return render_template("docs.html")


@main_bp.get("/contact")
def contact():
    return render_template("contact.html")


@main_bp.post("/contact")
def contact_submit():
    email = request.form.get("email", "").strip()
    message = request.form.get("message", "").strip()
    if "@" not in email or len(message) < 10:
        flash("Enter a valid email and a message of at least 10 characters.", "error")
        return redirect(url_for("main.contact"))
    flash("Your message has been prepared for the configured support service.", "success")
    return redirect(url_for("main.contact"))

