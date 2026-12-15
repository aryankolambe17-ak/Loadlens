from io import BytesIO

import pytest

from app import app
from models.business.profit import calculate_profit
from models.household.electricity import calculate_household


@pytest.fixture()
def client():
    app.config.update(TESTING=True)
    return app.test_client()


def test_household_calculation():
    result = calculate_household(
        [
            {"name": "Refrigerator", "power_watts": 150, "quantity": 1,
             "hours_per_day": 24, "days_per_month": 30},
            {"name": "Air conditioner", "power_watts": 1200, "quantity": 1,
             "hours_per_day": 6, "days_per_month": 30},
        ],
        {"rate": 0.18},
        fixed_charges=5,
    )
    assert result["monthly_kwh"] == 324
    assert result["monthly_cost"] == 63.32
    assert result["annual_cost"] == 759.84


def test_slab_tariff():
    result = calculate_household(
        [{"name": "Load", "power_watts": 1000, "quantity": 1,
          "hours_per_day": 1, "days_per_month": 30}],
        {"slabs": [{"up_to_kwh": 20, "rate": 0.10}, {"up_to_kwh": 100, "rate": 0.20}]},
    )
    assert result["energy_cost"] == 4


def test_business_profit():
    result = calculate_profit(
        [
            {"name": "A", "price": 45, "variable_cost": 18, "quantity": 80,
             "capacity": 150, "demand_limit": 120},
            {"name": "B", "price": 65, "variable_cost": 31, "quantity": 55,
             "capacity": 100, "demand_limit": 90},
        ],
        1200,
    )
    assert result["revenue"] == 7175
    assert result["profit"] == 2830
    assert result["gradient"] == [27.0, 34.0]
    assert result["all_constraints_feasible"] is True


def test_dataset_upload_and_quality_metadata(client):
    response = client.post(
        "/api/datasets/upload",
        data={"file": (BytesIO(b"x,y\n1,2\n2,not-a-number\n3,6\n"), "sample.csv")},
        content_type="multipart/form-data",
    )
    assert response.status_code == 200
    assert response.json["metadata"]["rows"] == 3
    assert response.json["metadata"]["invalid_numeric_values"]["y"] == 1

