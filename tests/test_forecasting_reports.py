import pytest
import uuid

from engine.forecasting import forecast


def test_forecasting_metrics():
    result = forecast([1, 2, 3, 4, 5], horizon=2)
    assert result["forecast"] == [6.0, 7.0]
    assert result["metrics"]["rmse"] == pytest.approx(0, abs=1e-12)


def test_report_download_and_export(client):
    suffix = uuid.uuid4().hex
    project_name = f"Report project {suffix}"
    client.post(
        "/auth/register",
        data={"name": "Report User", "email": f"report-{suffix}@example.test", "password": "password123"},
    )
    client.post(
        "/workspace/projects/new",
        data={
            "name": project_name,
            "industry": "Small business intelligence",
            "problem_type": "Small-business profit optimisation",
            "description": "Testing report generation.",
        },
    )
    from database.db import get_db
    from app import app
    with app.app_context():
        project_id = get_db().execute(
            "SELECT id FROM projects WHERE name = ?", (project_name,)
        ).fetchone()["id"]
    pdf = client.post("/api/reports/generate", json={"project_id": project_id, "analysis": {"status": "converged"}})
    csv = client.post(
        "/api/reports/export",
        json={"project_id": project_id, "format": "csv", "rows": [{"x": 1, "y": 2}]},
    )
    assert pdf.status_code == 200
    assert pdf.content_type == "application/pdf"
    assert csv.status_code == 200
    assert csv.content_type.startswith("text/csv")
