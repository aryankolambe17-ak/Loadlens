from dataclasses import dataclass

from engine.expression_parser import ExpressionValidationError, parse_expression
from engine.gradient import gradient
from engine.hessian import hessian


@dataclass(frozen=True)
class Product:
    name: str
    price: float
    variable_cost: float
    quantity: float
    capacity: float
    demand_limit: float

    def __post_init__(self):
        if not self.name.strip():
            raise ExpressionValidationError("Every product requires a name")
        if self.price < 0 or self.variable_cost < 0:
            raise ExpressionValidationError("Prices and costs cannot be negative")
        if self.quantity < 0 or self.capacity < 0 or self.demand_limit < 0:
            raise ExpressionValidationError("Quantities and limits cannot be negative")


def calculate_profit(products, fixed_cost):
    if len(products) != 2:
        raise ExpressionValidationError("The initial business model supports exactly two products")
    items = [Product(**product) for product in products]
    fixed_cost = float(fixed_cost)
    if fixed_cost < 0:
        raise ExpressionValidationError("Fixed cost cannot be negative")
    revenue = sum(item.price * item.quantity for item in items)
    variable_cost = sum(item.variable_cost * item.quantity for item in items)
    profit = revenue - variable_cost - fixed_cost
    expression = (
        f"({items[0].price}-{items[0].variable_cost})*x"
        f" + ({items[1].price}-{items[1].variable_cost})*y"
        f" - {fixed_cost}"
    )
    parsed = parse_expression(expression, ["x", "y"])
    substitutions = {
        parsed.variables[0]: items[0].quantity,
        parsed.variables[1]: items[1].quantity,
    }
    gradient_values = [float(item.subs(substitutions)) for item in gradient(parsed)]
    hessian_matrix = hessian(parsed)
    constraints = []
    for item in items:
        constraints.append({
            "name": item.name,
            "capacity": item.capacity,
            "demand_limit": item.demand_limit,
            "quantity": item.quantity,
            "feasible": item.quantity <= item.capacity and item.quantity <= item.demand_limit,
        })
    return {
        "expression": expression,
        "revenue": round(revenue, 2),
        "variable_cost": round(variable_cost, 2),
        "fixed_cost": round(fixed_cost, 2),
        "profit": round(profit, 2),
        "gradient": gradient_values,
        "hessian": [[str(value) for value in row] for row in hessian_matrix.tolist()],
        "constraints": constraints,
        "all_constraints_feasible": all(item["feasible"] for item in constraints),
        "assumptions": "Linear price, cost and demand relationships; no economies of scale or taxes.",
    }

