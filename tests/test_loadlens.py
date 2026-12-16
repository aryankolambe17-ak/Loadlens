import pytest
from sympy import simplify, sympify
from app import app, db, parse_expression

@pytest.fixture
def client():
    app.config.update(TESTING=True)
    with app.app_context():
        db.create_all()
    with app.test_client() as client:
        yield client


def test_dashboard(client):
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    assert response.get_json()["projects"] >= 0


def test_partial_derivatives():
    response = app.test_client().post("/api/math/differentiate", json={
        "expression": "x**2 + 3*x*y + 2*y**2",
        "variable": "x",
        "variables": ["x", "y"],
        "order": 1,
    })
    assert response.status_code == 200
    assert "2*x + 3*y" in response.get_json()["symbolic"]


def test_gradient_hessian():
    response = app.test_client().post("/api/math/gradient", json={
        "expression": "x**2 + y**2",
        "variables": ["x", "y"],
    })
    data = response.get_json()
    assert data["gradient"] == ["2*x", "2*y"]
    assert data["hessian"] == [["2", "0"], ["0", "2"]]


def test_security_rejects_import():
    with pytest.raises(ValueError):
        parse_expression("__import__('os').system('dir')", ["x"])


def test_unsupported_variable():
    with pytest.raises(ValueError):
        parse_expression("x + z", ["x"])


def test_electricity(client):
    response = client.post("/api/industries/electricity", json={
        "appliances": [{"name": "Lamp", "watts": 100, "quantity": 1, "hours": 10, "days": 30}],
        "tariff": 10,
        "additional_charges": 0,
    })
    data = response.get_json()
    assert data["total_kwh"] == 30
    assert data["monthly_cost"] == 300


def test_business(client):
    response = client.post("/api/industries/business", json={
        "fixed_cost": 100,
        "products": [{"name": "A", "price": 20, "quantity": 10, "variable_cost": 5}],
    })
    data = response.get_json()
    assert data["revenue"] == 200
    assert data["profit"] == 50


def test_manufacturing(client):
    response = client.post("/api/industries/manufacturing", json={
        "quantity": 100, "material_per_unit": 2, "material_price": 5,
        "labour_cost": 300, "machine_cost": 500, "available_material": 300,
        "machine_capacity": 120, "waste_rate": 0,
    })
    data = response.get_json()
    assert data["total_cost"] == 1800
    assert data["cost_per_unit"] == 18


def test_logistics(client):
    response = client.post("/api/industries/logistics", json={
        "supply": [100, 80],
        "demand": [90, 70, 20],
        "cost_matrix": [[8, 6, 10], [9, 7, 4]],
    })
    assert response.status_code == 200
    assert response.get_json()["total_cost"] >= 0


def test_agriculture(client):
    response = client.post("/api/industries/agriculture", json={
        "land_area": 10, "water": 100, "fertilizer": 50,
        "water_cost": 0.1, "fertilizer_cost": 1, "crop_price": 5,
        "yield_params": {"a": 10, "b": 0.2, "c": 0.15, "d": 0.001, "e": 0.002, "g": 0.0005},
    })
    assert response.status_code == 200
    assert response.get_json()["yield"] >= 0


@pytest.mark.parametrize(
    ("expression", "variable", "order", "expected"),
    [
        ("x**3 + 2*x**2 + 5*x + 7", "x", 1, "3*x**2 + 4*x + 5"),
        ("x**3 + 2*x**2 + 5*x + 7", "x", 2, "6*x + 4"),
        ("x**3 + 2*x**2 + 5*x + 7", "x", 3, "6"),
        ("sin(x)", "x", 1, "cos(x)"),
        ("exp(x)", "x", 1, "exp(x)"),
    ],
)
def test_exact_derivative_cases(expression, variable, order, expected):
    response = app.test_client().post("/api/math/differentiate", json={
        "expression": expression, "variable": variable, "variables": [variable], "order": order,
    })
    assert response.status_code == 200
    assert simplify(sympify(response.get_json()["symbolic"]) - sympify(expected)) == 0


def test_mixed_partial_and_hessian():
    response = app.test_client().post("/api/math/higher-order", json={
        "expression": "x**2*y + x*y**2",
        "variables": ["x", "y"],
        "steps": [{"variable": "x", "order": 1}, {"variable": "y", "order": 1}],
    })
    assert response.status_code == 200
    assert simplify(response.get_json()["symbolic"]) == simplify("2*x + 2*y")


def test_jacobian_directional_and_taylor():
    jacobian = app.test_client().post("/api/math/jacobian", json={
        "components": ["x**2 + y", "x*y"],
        "variables": ["x", "y"],
    })
    assert jacobian.status_code == 200
    assert jacobian.get_json()["jacobian"] == [["2*x", "1"], ["y", "x"]]

    directional = app.test_client().post("/api/math/directional-derivative", json={
        "expression": "x**2 + y**2",
        "variables": ["x", "y"],
        "direction": [1, 1],
        "point": {"x": 1, "y": 2},
    })
    assert directional.status_code == 200
    assert simplify(directional.get_json()["symbolic"]) == simplify("sqrt(2)*x + sqrt(2)*y")

    taylor = app.test_client().post("/api/math/taylor", json={
        "expression": "x**2 + y**2",
        "variables": ["x", "y"],
        "point": {"x": 1, "y": 1},
        "degree": 2,
    })
    assert taylor.status_code == 200
    assert "x" in taylor.get_json()["symbolic"]


def test_critical_point_minimum_and_saddle():
    minimum = app.test_client().post("/api/math/critical-points", json={
        "expression": "x**2 + y**2", "variables": ["x", "y"],
    })
    points = minimum.get_json()["stationary_points"]
    assert any(p["point"] == {"x": "0", "y": "0"} and p["classification"] == "local minimum" for p in points)

    saddle = app.test_client().post("/api/math/critical-points", json={
        "expression": "x*y + x**2", "variables": ["x", "y"],
    })
    points = saddle.get_json()["stationary_points"]
    assert any(p["point"] == {"x": "0", "y": "0"} and p["classification"] == "saddle point" for p in points)


def test_invalid_and_security_math_requests():
    invalid = app.test_client().post("/api/math/differentiate", json={
        "expression": "z**2", "variable": "z", "variables": ["x"],
    })
    assert invalid.status_code == 400

    unsafe = app.test_client().post("/api/math/differentiate", json={
        "expression": "__import__('os')", "variable": "x", "variables": ["x"],
    })
    assert unsafe.status_code == 400


def test_partial_and_higher_order_operations():
    client = app.test_client()
    for variable, expected in [("x", "2*x + 3*y"), ("y", "3*x + 4*y")]:
        response = client.post("/api/math/partial", json={
            "expression": "x**2 + 3*x*y + 2*y**2",
            "variables": ["x", "y"],
            "variable": variable,
        })
        assert response.status_code == 200
        assert simplify(sympify(response.get_json()["symbolic"]) - sympify(expected)) == 0

    for steps, expected in [
        ([{"variable": "x", "order": 2}], "2"),
        ([{"variable": "y", "order": 2}], "4"),
        ([{"variable": "x"}, {"variable": "y"}], "3"),
    ]:
        response = client.post("/api/math/higher-order", json={
            "expression": "x**2 + 3*x*y + 2*y**2",
            "variables": ["x", "y"],
            "steps": steps,
        })
        assert response.status_code == 200
        assert simplify(response.get_json()["symbolic"]) == simplify(expected)


def test_implicit_parametric_and_logarithmic_operations():
    client = app.test_client()
    implicit = client.post("/api/math/differentiate", json={
        "expression": "x**2 + y**2 - 25",
        "variables": ["x", "y"],
        "variable": "x",
        "dependent_variable": "y",
        "operation": "implicit",
    })
    assert implicit.status_code == 200
    assert simplify(sympify(implicit.get_json()["symbolic"]) - sympify("-x/y")) == 0

    parametric = client.post("/api/math/differentiate", json={
        "variables": ["t"], "variable": "t", "operation": "parametric",
        "parameter": "t", "x_expression": "t**2", "y_expression": "t**3",
    })
    assert parametric.status_code == 200
    assert simplify(sympify(parametric.get_json()["symbolic"]) - sympify("3*t/2")) == 0

    logarithmic = client.post("/api/math/differentiate", json={
        "expression": "x**2 + 1", "variables": ["x"], "variable": "x",
        "operation": "logarithmic", "order": 1,
    })
    assert logarithmic.status_code == 200
    assert simplify(sympify(logarithmic.get_json()["symbolic"]) - sympify("2*x")) == 0


@pytest.mark.parametrize("method", ["forward", "backward", "central"])
def test_numerical_differentiation_methods(method):
    response = app.test_client().post("/api/math/numerical-derivative", json={
        "expression": "x**2", "variables": ["x"], "variable": "x",
        "point": {"x": 2}, "step": 0.00001, "method": method,
    })
    assert response.status_code == 200
    assert response.get_json()["method"] == method
    assert response.get_json()["approximation"] == pytest.approx(4, abs=0.001)


def test_total_differential_and_taylor_operations():
    client = app.test_client()
    total = client.post("/api/math/total-differential", json={
        "expression": "x**2 + y**2", "variables": ["x", "y"],
    })
    assert total.status_code == 200
    assert simplify(sympify(total.get_json()["symbolic"]) - sympify("2*x*dx + 2*y*dy")) == 0

    taylor = client.post("/api/math/taylor", json={
        "expression": "x**2 + y**2", "variables": ["x", "y"],
        "point": {"x": 1, "y": 1}, "degree": 2,
    })
    assert taylor.status_code == 200
    assert simplify(sympify(taylor.get_json()["symbolic"]) - sympify("x**2 + y**2")) == 0


def test_numerical_derivative_rejects_bad_inputs():
    response = app.test_client().post("/api/math/numerical-derivative", json={
        "expression": "x**2", "variables": ["x"], "variable": "x",
        "point": {"x": 2}, "step": 0, "method": "central",
    })
    assert response.status_code == 400

    domain = app.test_client().post("/api/math/numerical-derivative", json={
        "expression": "log(x)", "variables": ["x"], "variable": "x",
        "point": {"x": 0}, "step": 0.001, "method": "central",
    })
    assert domain.status_code == 400


def test_logarithmic_domain_and_parametric_singularity():
    client = app.test_client()
    logarithmic = client.post("/api/math/differentiate", json={
        "expression": "x", "variables": ["x"], "variable": "x",
        "operation": "logarithmic", "order": 1, "point": {"x": -1},
    })
    assert logarithmic.status_code == 400

    parametric = client.post("/api/math/differentiate", json={
        "variables": ["t"], "variable": "t", "operation": "parametric",
        "parameter": "t", "x_expression": "1", "y_expression": "t**2",
    })
    assert parametric.status_code == 400


def test_derivative_calculator_operation_acceptance_cases():
    client = app.test_client()

    def symbolic(response, expected):
        assert response.status_code == 200, response.get_json()
        assert simplify(sympify(response.get_json()["symbolic"]) - sympify(expected)) == 0

    for order, expected in [
        (1, "3*x**2 + 4*x + 5"),
        (2, "6*x + 4"),
        (3, "6"),
    ]:
        response = client.post("/api/math/differentiate", json={
            "expression": "x**3 + 2*x**2 + 5*x + 7",
            "variables": ["x"], "variable": "x", "order": order,
        })
        symbolic(response, expected)

    partial = client.post("/api/math/partial", json={
        "expression": "x**2 + 3*x*y + 2*y**2",
        "variables": ["x", "y"], "variable": "x",
    })
    symbolic(partial, "2*x + 3*y")

    higher = client.post("/api/math/higher-order", json={
        "expression": "x**2*y + x*y**2", "variables": ["x", "y"],
        "steps": [{"variable": "x", "order": 1}, {"variable": "y", "order": 1}],
    })
    symbolic(higher, "2*x + 2*y")

    gradient = client.post("/api/math/gradient", json={
        "expression": "x**2 + 3*x*y + 2*y**2", "variables": ["x", "y"],
    }).get_json()
    assert gradient["gradient"] == ["2*x + 3*y", "3*x + 4*y"]

    hessian = client.post("/api/math/hessian", json={
        "expression": "x**2 + 3*x*y + 2*y**2", "variables": ["x", "y"],
    }).get_json()
    assert hessian["hessian"] == [["2", "3"], ["3", "4"]]

    jacobian = client.post("/api/math/jacobian", json={
        "components": ["x**2 + y", "x*y"], "variables": ["x", "y"],
    }).get_json()
    assert jacobian["jacobian"] == [["2*x", "1"], ["y", "x"]]

    directional = client.post("/api/math/directional-derivative", json={
        "expression": "x**2 + y**2", "variables": ["x", "y"],
        "point": {"x": 1, "y": 2}, "direction": [1, 1],
    }).get_json()
    assert simplify(sympify(directional["symbolic"]) - sympify("sqrt(2)*(x+y)")) == 0
    assert directional["numerical"] == pytest.approx(6 / (2 ** 0.5))

    total = client.post("/api/math/total-differential", json={
        "expression": "x**2 + 3*x*y", "variables": ["x", "y"],
    })
    symbolic(total, "(2*x + 3*y)*dx + 3*x*dy")

    numerical = client.post("/api/math/numerical-derivative", json={
        "expression": "x**2", "variables": ["x"], "variable": "x",
        "point": {"x": 3}, "step": 0.00001, "method": "central",
    })
    assert numerical.status_code == 200, numerical.get_json()
    assert numerical.get_json()["approximation"] == pytest.approx(6, abs=0.001)
    assert numerical.get_json()["method"] == "central"

    implicit = client.post("/api/math/differentiate", json={
        "expression": "x**2 + y**2 - 25", "variables": ["x", "y"],
        "variable": "x", "dependent_variable": "y", "operation": "implicit",
    })
    symbolic(implicit, "-x/y")

    parametric = client.post("/api/math/differentiate", json={
        "variables": ["t"], "variable": "t", "operation": "parametric",
        "parameter": "t", "x_expression": "t", "y_expression": "t**2",
    })
    symbolic(parametric, "2*t")

    logarithmic = client.post("/api/math/differentiate", json={
        "expression": "x**3", "variables": ["x"], "variable": "x",
        "operation": "logarithmic", "order": 1, "point": {"x": 1},
    })
    symbolic(logarithmic, "3*x**2")

    taylor = client.post("/api/math/taylor", json={
        "expression": "x**2 + y**2", "variables": ["x", "y"],
        "point": {"x": 1, "y": 1}, "degree": 2,
    })
    symbolic(taylor, "x**2 + y**2")


@pytest.mark.parametrize(
    "expression",
    [
        "__import__('os').system('whoami')",
        "x.__class__",
        "sin.__globals__",
        "x**101",
        "x + " * 90 + "x",
        "x / 0",
    ],
)
def test_safe_parser_rejects_unsafe_or_excessive_expression(expression):
    with pytest.raises(ValueError):
        parse_expression(expression, ["x"])


def test_safe_parser_supports_allowlisted_math():
    expr = parse_expression("sin(x) + exp(x) + log(x) + sqrt(x) + pi", ["x"])
    expected = sympify("sin(x) + exp(x) + log(x) + sqrt(x) + pi")
    assert simplify(expr - expected) == 0


def test_public_demo_mode_disables_shared_data_writes(monkeypatch):
    monkeypatch.setitem(app.config, "PUBLIC_DEMO_MODE", True)
    client = app.test_client()

    dashboard = client.get("/api/dashboard")
    assert dashboard.status_code == 200
    assert dashboard.get_json()["persistence_enabled"] is False
    assert dashboard.get_json()["recent_projects"] == []
    assert b"Public demo" in client.get("/derivatives").data

    listing = client.get("/api/projects")
    assert listing.status_code == 200
    assert listing.get_json()["projects"] == []

    create = client.post("/api/projects", json={"name": "Public", "industry": "General"})
    assert create.status_code == 403

    upload = client.post("/api/datasets/upload", data={})
    assert upload.status_code == 403

    calculation = client.post("/api/math/differentiate", json={
        "expression": "x**2", "variables": ["x"], "variable": "x", "order": 1,
    })
    assert calculation.status_code == 200
    assert client.get("/api/dashboard").get_json()["calculations"] == 0
