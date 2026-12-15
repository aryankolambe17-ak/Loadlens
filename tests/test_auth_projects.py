import uuid

from app import app
from database.db import get_db


def test_project_data_is_isolated(client):
    suffix = uuid.uuid4().hex
    first_email = f"first-{suffix}@example.test"
    second_email = f"second-{suffix}@example.test"
    client.post(
        "/auth/register",
        data={"name": "First User", "email": first_email, "password": "password123"},
    )
    client.post(
        "/workspace/projects/new",
        data={
            "name": "Private project",
            "industry": "Household and resource management",
            "problem_type": "Household electricity optimisation",
            "description": "Private.",
        },
    )
    with app.app_context():
        project_id = get_db().execute(
            "SELECT id FROM projects WHERE name = ?", ("Private project",)
        ).fetchone()["id"]
    client.post("/auth/logout")
    client.post(
        "/auth/register",
        data={"name": "Second User", "email": second_email, "password": "password123"},
    )
    assert client.get(f"/workspace/projects/{project_id}").status_code == 404
    assert client.post(f"/workspace/projects/{project_id}/duplicate").status_code == 404


def test_main_navigation_routes(client):
    for route in ["/", "/about", "/industries", "/foundation", "/docs", "/contact"]:
        assert client.get(route).status_code == 200
