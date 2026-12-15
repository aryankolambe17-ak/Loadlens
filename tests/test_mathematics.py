import pytest

from app import app
from engine.expression_parser import ExpressionValidationError, parse_expression
from engine.gradient import gradient
from engine.hessian import hessian
from engine.jacobian import jacobian


@pytest.fixture()
def client():
    app.config.update(TESTING=True)
    return app.test_client()


def test_known_derivatives_and_hessian():
    parsed = parse_expression("x**2 + 3*x*y + 2*y**2", ["x", "y"])
    assert [str(item) for item in gradient(parsed)] == ["2*x + 3*y", "3*x + 4*y"]
    assert [[str(item) for item in row] for row in hessian(parsed).tolist()] == [
        ["2", "3"],
        ["3", "4"],
    ]


def test_jacobian():
    parsed = parse_expression("x**2 + y", ["x", "y"])
    second = parse_expression("x*y", ["x", "y"])
    matrix = jacobian([parsed.expression, second.expression], parsed.variables)
    assert [[str(item) for item in row] for row in matrix.tolist()] == [
        ["2*x", "1"],
        ["y", "x"],
    ]


def test_parser_rejects_code_execution():
    with pytest.raises(ExpressionValidationError):
        parse_expression("__import__('os').system('echo unsafe')", ["x"])


def test_math_api_returns_known_values(client):
    response = client.post(
        "/api/math/gradient",
        json={
            "expression": "x**2 + 3*x*y + 2*y**2",
            "variables": ["x", "y"],
            "point": {"x": 1, "y": 2},
        },
    )
    assert response.status_code == 200
    assert response.json["numeric"] == [8.0, 11.0]


def test_math_api_rejects_division_by_zero(client):
    response = client.post(
        "/api/math/validate",
        json={"expression": "x / 0", "variables": ["x"]},
    )
    assert response.status_code == 400
    assert "unsupported infinite" in response.json["error"]

