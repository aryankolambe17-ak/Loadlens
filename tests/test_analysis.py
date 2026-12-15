from engine.optimisation import optimise
from engine.sensitivity import sensitivity_analysis
from engine.simulation import simulate


def test_simulation_change():
    result = simulate("x**2+y**2", ["x", "y"], {"x": 2, "y": 1}, {"x": 3, "y": 1.5})
    assert result["baseline_result"] == 5
    assert result["modified_result"] == 11.25
    assert result["absolute_change"] == 6.25


def test_constrained_optimisation():
    result = optimise(
        "(x-3)**2+(y-2)**2",
        ["x", "y"],
        {"x": 0, "y": 0},
        {"x": [-10, 10], "y": [-10, 10]},
        [{"type": "inequality", "direction": "less_equal", "expression": "x+y-5"}],
    )
    assert result["success"] is True
    assert result["feasible"] is True
    assert result["objective_value"] == 0
    assert result["final"] == [3.0, 2.0]


def test_sensitivity_is_reproducible():
    first = sensitivity_analysis(
        "2*x+3*y", ["x", "y"], {"x": 10, "y": 20}, seed=42, samples=1000
    )
    second = sensitivity_analysis(
        "2*x+3*y", ["x", "y"], {"x": 10, "y": 20}, seed=42, samples=1000
    )
    assert first["ranking"] == ["y", "x"]
    assert first["monte_carlo"] == second["monte_carlo"]

