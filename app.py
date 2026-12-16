from flask import Flask, jsonify, render_template, request, send_file
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from sympy import (
    symbols, sympify, diff, simplify, N, solve, Matrix, hessian,
    linsolve, lambdify, sin, cos, tan, exp, log, sqrt, pi, E,
    asin, acos, atan, sinh, cosh, tanh, coth,
    zoo, nan, oo,
)
from scipy.optimize import minimize
import numpy as np
import pandas as pd
from io import BytesIO, StringIO
from openpyxl import Workbook
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas
import ast
import operator
import secrets
import os, io, csv, json, math, traceback
from werkzeug.utils import secure_filename

app = Flask(__name__)
app_env = os.environ.get("APP_ENV", "development").lower()
data_dir = os.environ.get("LOADLENS_DATA_DIR")
database_url = os.environ.get("DATABASE_URL")
public_demo_mode = os.environ.get("PUBLIC_DEMO_MODE", "false").lower() in {"1", "true", "yes"}
if app_env == "production" and not public_demo_mode:
    raise RuntimeError("Enable PUBLIC_DEMO_MODE until project storage has authenticated user isolation.")
if database_url and database_url.startswith("postgres://"):
    database_url = database_url.replace("postgres://", "postgresql+psycopg://", 1)
elif database_url and database_url.startswith("postgresql://"):
    database_url = database_url.replace("postgresql://", "postgresql+psycopg://", 1)
elif not database_url and data_dir:
    os.makedirs(data_dir, exist_ok=True)
    database_path = os.path.join(data_dir, "loadlens.db").replace("\\", "/")
    database_url = "sqlite:///" + database_path

if app_env == "production" and not os.environ.get("SECRET_KEY"):
    raise RuntimeError("SECRET_KEY must be configured in production.")

app.config["SQLALCHEMY_DATABASE_URI"] = database_url or "sqlite:///loadlens.db"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["PUBLIC_DEMO_MODE"] = public_demo_mode
app.config["UPLOAD_FOLDER"] = os.path.join(data_dir, "uploads") if data_dir else os.path.join(app.root_path, "uploads")
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = app_env == "production"
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
db = SQLAlchemy(app)


@app.context_processor
def inject_deployment_flags():
    return {"public_demo_mode": app.config["PUBLIC_DEMO_MODE"]}


class Project(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    industry = db.Column(db.String(80), nullable=False)
    model_name = db.Column(db.String(120), default="")
    objective = db.Column(db.String(40), default="maximize")
    expression = db.Column(db.Text, default="")
    payload = db.Column(db.Text, default="{}")
    created_at = db.Column(db.DateTime, server_default=db.func.now())


class Calculation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    kind = db.Column(db.String(80), nullable=False)
    input_text = db.Column(db.Text, nullable=False)
    output_text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, server_default=db.func.now())


class Dataset(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    filename = db.Column(db.String(300), nullable=False)
    row_count = db.Column(db.Integer, default=0)
    created_at = db.Column(db.DateTime, server_default=db.func.now())


with app.app_context():
    db.create_all()


ALLOWED_FUNCTIONS = {
    "sin": sin, "cos": cos, "tan": tan, "exp": exp, "log": log,
    "sqrt": sqrt, "pi": pi, "E": E, "asin": asin, "acos": acos,
    "atan": atan, "sinh": sinh, "cosh": cosh, "tanh": tanh,
    "coth": coth,
}


class SafeExpressionBuilder(ast.NodeVisitor):
    binary_operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Pow: operator.pow,
    }

    def __init__(self, names):
        self.symbols = {name: symbols(name) for name in names}
        self.constants = {"pi": pi, "E": E}

    def visit_Expression(self, node):
        return self.visit(node.body)

    def visit_Constant(self, node):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ValueError("Only numeric constants are supported.")
        if isinstance(node.value, float) and not math.isfinite(node.value):
            raise ValueError("Numeric constants must be finite.")
        if isinstance(node.value, int) and abs(node.value) > 10**12:
            raise ValueError("Numeric constants are too large.")
        return sympify(node.value)

    def visit_Name(self, node):
        if node.id in self.symbols:
            return self.symbols[node.id]
        if node.id in self.constants:
            return self.constants[node.id]
        raise ValueError("Unsupported symbol: " + node.id)

    def visit_UnaryOp(self, node):
        value = self.visit(node.operand)
        if isinstance(node.op, ast.UAdd):
            return value
        if isinstance(node.op, ast.USub):
            return -value
        raise ValueError("Unsupported unary operator.")

    def visit_BinOp(self, node):
        operation = self.binary_operators.get(type(node.op))
        if operation is None:
            raise ValueError("Unsupported mathematical operator.")
        left = self.visit(node.left)
        right = self.visit(node.right)
        if isinstance(node.op, ast.Div) and right == 0:
            raise ValueError("Division by zero is not allowed.")
        if isinstance(node.op, ast.Pow):
            if right.free_symbols:
                raise ValueError("Exponents must be numeric constants.")
            try:
                exponent = float(N(right))
            except (TypeError, ValueError, OverflowError) as exc:
                raise ValueError("Exponent is invalid.") from exc
            if not math.isfinite(exponent) or abs(exponent) > 100:
                raise ValueError("Exponent magnitude must not exceed 100.")
        try:
            return operation(left, right)
        except (ArithmeticError, TypeError, ValueError) as exc:
            raise ValueError("Invalid arithmetic in expression.") from exc

    def visit_Call(self, node):
        if not isinstance(node.func, ast.Name) or node.func.id not in ALLOWED_FUNCTIONS:
            raise ValueError("Only allowlisted mathematical functions are supported.")
        if node.keywords:
            raise ValueError("Named function arguments are not supported.")
        args = [self.visit(arg) for arg in node.args]
        function = ALLOWED_FUNCTIONS[node.func.id]
        if node.func.id in {"pi", "E"} or not callable(function):
            raise ValueError("Mathematical constants cannot be called.")
        try:
            return function(*args)
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid arguments for " + node.func.id + ".") from exc

    def generic_visit(self, node):
        raise ValueError("Unsupported syntax in mathematical expression.")


def parse_expression(text, variable_names):
    if not isinstance(text, str) or len(text.strip()) == 0:
        raise ValueError("Expression is required.")
    if len(text) > 500:
        raise ValueError("Expression is too complex.")
    variable_names = validate_variable_names(variable_names)
    try:
        tree = ast.parse(text, mode="eval")
    except SyntaxError as exc:
        raise ValueError("Could not parse the mathematical expression.") from exc
    nodes = list(ast.walk(tree))
    if len(nodes) > 80:
        raise ValueError("Expression has too many operations.")

    def depth(node):
        children = list(ast.iter_child_nodes(node))
        return 1 + max((depth(child) for child in children), default=0)

    if depth(tree) > 24:
        raise ValueError("Expression is nested too deeply.")
    expr = SafeExpressionBuilder(variable_names).visit(tree)
    if expr.has(zoo, nan, oo, -oo):
        raise ValueError("Expression contains an undefined constant or division by zero.")
    allowed = set(expr.free_symbols)
    allowed_names = set(symbols(name) for name in variable_names)
    if not allowed.issubset(allowed_names):
        extra = sorted(str(s) for s in allowed - allowed_names)
        raise ValueError("Unsupported variables: " + ", ".join(extra))
    return expr


def finite_point(point, expr, variables):
    try:
        values = expr.subs(dict(zip(variables, point))).evalf()
        return float(N(values))
    except Exception:
        return None


def validate_variable_names(names):
    if not isinstance(names, list) or not names:
        raise ValueError("At least one variable is required.")
    if len(names) > 8:
        raise ValueError("A maximum of eight variables is supported.")
    cleaned = []
    for name in names:
        if not isinstance(name, str) or not name.strip():
            raise ValueError("Variable names must be non-empty.")
        name = name.strip()
        if not name.isidentifier():
            raise ValueError("Variable names must be valid identifiers.")
        if name in cleaned:
            raise ValueError("Variable names must be unique.")
        cleaned.append(name)
    return cleaned


def parse_point(point, variable_objects):
    if point is None:
        return None
    if not isinstance(point, dict):
        raise ValueError("Evaluation point must be a JSON object.")
    substitutions = {}
    for variable in variable_objects:
        key = str(variable)
        if key not in point:
            continue
        try:
            substitutions[variable] = float(point[key])
        except (TypeError, ValueError) as exc:
            raise ValueError("Evaluation point values must be numeric.") from exc
    return substitutions


def numerical_evaluation(expr, substitutions):
    if not substitutions:
        return None
    try:
        value = N(expr.subs(substitutions))
        if value.is_real is False:
            return None
        return float(value)
    except Exception:
        return None


def json_error(message, status=400):
    return jsonify({"ok": False, "error": message}), status


@app.route("/")
def index():
    return render_template("dashboard.html")


@app.route("/dashboard")
def dashboard():
    return render_template("dashboard.html")


@app.route("/api/dashboard")
def api_dashboard():
    if app.config["PUBLIC_DEMO_MODE"]:
        return jsonify({
            "projects": 0,
            "calculations": 0,
            "optimizations": 0,
            "industry_distribution": [],
            "recent_calculations": [],
            "recent_projects": [],
            "public_demo_mode": True,
            "persistence_enabled": False,
        })
    projects = Project.query.count()
    calculations = Calculation.query.count()
    optimization_count = Project.query.filter_by(objective="minimize").count() + Project.query.filter_by(objective="maximize").count()
    return jsonify({
        "projects": projects,
        "calculations": calculations,
        "optimizations": optimization_count,
        "industry_distribution": [
            {"industry": row.industry, "count": row.count}
            for row in db.session.query(Project.industry, db.func.count(Project.id).label("count")).group_by(Project.industry).all()
        ],
        "recent_calculations": [
            {"kind": r.kind, "input": r.input_text, "output": r.output_text, "created_at": r.created_at.isoformat()}
            for r in Calculation.query.order_by(Calculation.id.desc()).limit(5).all()
        ],
        "recent_projects": [
            {"id": p.id, "name": p.name, "industry": p.industry, "model": p.model_name}
            for p in Project.query.order_by(Project.id.desc()).limit(5).all()
        ],
    })


@app.route("/api/math/differentiate", methods=["POST"])
def api_differentiate():
    data = request.get_json(silent=True) or {}
    try:
        variables = validate_variable_names(data.get("variables") or ["x"])
        operation = str(data.get("operation", "ordinary")).lower()
        variable_name = str(data.get("variable", variables[0]))
        if variable_name not in variables:
            return json_error("The differentiation variable must be one of the declared variables.")
        var = symbols(variable_name)
        order = int(data.get("order", 1))
        if operation == "numerical" and order == 0:
            order = 0
        elif order < 1 or order > 10:
            return json_error("Derivative order must be between 1 and 10.")
        dependent = str(data.get("dependent_variable", "y")).strip()

        if operation == "parametric":
            parameter_name = str(data.get("parameter", variable_name))
            parametric_names = variables + ([parameter_name] if parameter_name not in variables else [])
            x_expression = parse_expression(data.get("x_expression", ""), parametric_names)
            y_expression = parse_expression(data.get("y_expression", ""), parametric_names)
            parameter = symbols(parameter_name)
            dx_dt = diff(x_expression, parameter)
            dy_dt = diff(y_expression, parameter)
            if dx_dt == 0:
                return json_error("The parametric derivative is undefined because dx/dt is zero.")
            result = simplify(dy_dt / dx_dt)
            substitutions = parse_point(data.get("point"), [symbols(v) for v in parametric_names])
            numerical = numerical_evaluation(result, substitutions)
            original = f"x({parameter_name}) = {x_expression}, y({parameter_name}) = {y_expression}"
            return jsonify({
                "ok": True, "success": True, "operation": operation,
                "original": original, "variable": parameter_name, "order": 1,
                "symbolic": str(result), "numerical": numerical,
                "variables": parametric_names, "message": "Parametric derivative calculated successfully.",
            })

        expr = parse_expression(data.get("expression", ""), variables)
        if operation == "implicit":
            dependent_symbol = symbols(dependent)
            if dependent not in variables or dependent_symbol not in expr.free_symbols or var not in expr.free_symbols:
                return json_error("Implicit differentiation requires both declared variables in the equation.")
            derivative_symbol = symbols("d" + dependent)
            implicit_equation = diff(expr, var) + diff(expr, dependent_symbol) * derivative_symbol
            solutions = solve(implicit_equation, derivative_symbol)
            result = simplify(solutions[0]) if solutions else expr
        elif operation == "logarithmic":
            if order != 1:
                return json_error("Logarithmic differentiation currently supports the first derivative only.")
            log_point = parse_point(data.get("point"), [symbols(v) for v in variables])
            if log_point:
                function_value = numerical_evaluation(expr, log_point)
                if function_value is None or function_value <= 0:
                    return json_error("Logarithmic differentiation requires a positive expression value at the selected point.")
            result = simplify(expr * diff(log(expr), var))
        else:
            result = diff(expr, var, order)

        substitutions = parse_point(data.get("point"), [symbols(v) for v in variables])
        numerical = numerical_evaluation(result, substitutions)
        finite_difference = None
        if operation == "ordinary" and substitutions and var in substitutions:
            point_value = float(substitutions[var])
            step = float(data.get("step", 0.001))
            if step <= 0:
                raise ValueError("Finite-difference step must be positive.")
            base_subs = dict(substitutions)
            f = lambdify([symbols(v) for v in variables], expr, "numpy")
            args = [point_value if v == var else float(substitutions.get(v, 0)) for v in variables]
            args_forward = [point_value + step if v == var else float(substitutions.get(v, 0)) for v in variables]
            args_backward = [point_value - step if v == var else float(substitutions.get(v, 0)) for v in variables]
            y0 = float(f(*args))
            yf = float(f(*args_forward))
            yb = float(f(*args_backward))
            finite_difference = {
                "forward": (yf - y0) / step,
                "backward": (y0 - yb) / step,
                "central": (yf - yb) / (2 * step),
            }
        if not app.config["PUBLIC_DEMO_MODE"]:
            record = Calculation(kind="Differentiation", input_text=data.get("expression", ""), output_text=str(result))
            db.session.add(record)
            db.session.commit()
        return jsonify({
            "ok": True, "success": True, "operation": operation,
            "original": str(expr), "variable": str(var), "order": order,
            "symbolic": str(simplify(result)), "numerical": numerical,
            "finite_difference": finite_difference,
            "variables": variables,
            "message": "Symbolic derivative calculated successfully.",
        })
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/numerical-derivative", methods=["POST"])
def api_numerical_derivative():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x"])
        expr = parse_expression(data.get("expression", ""), names)
        variable_name = str(data.get("variable", names[0]))
        if variable_name not in names:
            return json_error("The differentiation variable must be declared.")
        substitutions = parse_point(data.get("point"), [symbols(name) for name in names])
        if substitutions is None or any(symbols(name) not in substitutions for name in names):
            return json_error("Provide a numeric evaluation point for every declared variable.")
        step = float(data.get("step", 0.001))
        if not math.isfinite(step) or step <= 0:
            return json_error("Finite-difference step must be a positive finite number.")
        method = str(data.get("method", "central")).lower()
        if method not in {"forward", "backward", "central"}:
            return json_error("Method must be forward, backward, or central.")
        variable = symbols(variable_name)
        ordered_vars = [symbols(name) for name in names]
        function = lambdify(ordered_vars, expr, modules=["numpy"])
        values = [substitutions[symbol] for symbol in ordered_vars]
        index = ordered_vars.index(variable)

        def evaluate(offset):
            args = list(values)
            args[index] += offset
            try:
                with np.errstate(divide="raise", invalid="raise", over="raise"):
                    result = float(function(*args))
            except FloatingPointError as exc:
                raise ValueError("The expression is undefined or non-finite at the selected point.") from exc
            if not math.isfinite(result):
                raise ValueError("The expression is not finite at the selected point.")
            return result

        at_point = evaluate(0)
        if method == "forward":
            approximation = (evaluate(step) - at_point) / step
        elif method == "backward":
            approximation = (at_point - evaluate(-step)) / step
        else:
            approximation = (evaluate(step) - evaluate(-step)) / (2 * step)
        return jsonify({"ok": True, "success": True, "operation": "numerical",
                        "expression": str(expr), "variable": variable_name,
                        "point": data.get("point"), "step": step, "method": method,
                        "approximation": approximation, "message": "Numerical derivative calculated successfully."})
    except (ValueError, TypeError, ZeroDivisionError, OverflowError) as exc:
        return json_error(str(exc))


@app.route("/api/math/partial", methods=["POST"])
def api_partial():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x"])
        expr = parse_expression(data.get("expression", ""), names)
        variable_name = str(data.get("variable", names[0]))
        if variable_name not in names:
            return json_error("The partial derivative variable must be declared.")
        order = int(data.get("order", 1))
        if order < 1 or order > 10:
            return json_error("Derivative order must be between 1 and 10.")
        variable = symbols(variable_name)
        result = simplify(diff(expr, variable, order))
        substitutions = parse_point(data.get("point"), [symbols(v) for v in names])
        numerical = numerical_evaluation(result, substitutions)
        return jsonify({"ok": True, "success": True, "operation": "partial",
                        "expression": str(expr), "variable": variable_name, "order": order,
                        "result": str(result), "symbolic": str(result), "numerical": numerical,
                        "variables": names, "message": "Partial derivative calculated successfully."})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/higher-order", methods=["POST"])
def api_higher_order():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x"])
        expr = parse_expression(data.get("expression", ""), names)
        steps = data.get("steps") or []
        if not isinstance(steps, list) or not steps:
            raise ValueError("Provide at least one differentiation step.")
        result = expr
        applied = []
        for step in steps:
            if not isinstance(step, dict):
                raise ValueError("Differentiation steps must contain variable and order fields.")
            name = str(step.get("variable", "")).strip()
            order = int(step.get("order", 1))
            if name not in names:
                raise ValueError("Differentiation steps must use declared variables.")
            if order < 1 or order > 10:
                raise ValueError("Derivative order must be between 1 and 10.")
            result = diff(result, symbols(name), order)
            applied.append({"variable": name, "order": order})
        result = simplify(result)
        substitutions = parse_point(data.get("point"), [symbols(v) for v in names])
        return jsonify({"ok": True, "success": True, "operation": "higher-order",
                        "expression": str(expr), "steps": applied, "symbolic": str(result),
                        "numerical": numerical_evaluation(result, substitutions),
                        "variables": names, "message": "Higher-order derivative calculated successfully."})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/gradient", methods=["POST"])
def api_gradient():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x", "y"])
        expr = parse_expression(data.get("expression", ""), names)
        vars = [symbols(n) for n in names]
        grad = [simplify(diff(expr, v)) for v in vars]
        H = hessian(expr, vars)
        substitutions = parse_point(data.get("point"), vars)
        grad_values = [numerical_evaluation(g, substitutions) for g in grad] if substitutions else None
        eig = None
        classification = "Not evaluated"
        if substitutions:
            numeric_h = H.subs(substitutions).evalf()
            eigen_result = numeric_h.eigenvals()
            eig = []
            for eigenvalue, multiplicity in eigen_result.items():
                eig.extend([float(N(eigenvalue))] * int(multiplicity))
            if eig and all(value > 1e-8 for value in eig):
                classification = "Positive definite"
            elif eig and all(value < -1e-8 for value in eig):
                classification = "Negative definite"
            elif any(value > 1e-8 for value in eig) and any(value < -1e-8 for value in eig):
                classification = "Indefinite"
            else:
                classification = "Singular or inconclusive"
        return jsonify({
            "ok": True, "success": True, "operation": "gradient",
            "expression": str(expr), "variables": names,
            "gradient": [str(g) for g in grad],
            "hessian": [[str(H[i, j]) for j in range(len(vars))] for i in range(len(vars))],
            "gradient_values": grad_values, "eigenvalues": eig,
            "definiteness": classification,
            "result": {"gradient": [str(g) for g in grad],
                       "hessian": [[str(H[i, j]) for j in range(len(vars))] for i in range(len(vars))]},
            "message": "Gradient and Hessian calculated successfully.",
        })
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/hessian", methods=["POST"])
def api_hessian():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x", "y"])
        expr = parse_expression(data.get("expression", ""), names)
        vars = [symbols(v) for v in names]
        H = hessian(expr, vars)
        substitutions = parse_point(data.get("point"), vars)
        eigenvalues = None
        classification = "Not evaluated"
        if substitutions:
            numeric_h = H.subs(substitutions).evalf()
            eigenvalues = []
            for eigenvalue, multiplicity in numeric_h.eigenvals().items():
                eigenvalues.extend([float(N(eigenvalue))] * int(multiplicity))
            if eigenvalues and all(value > 1e-8 for value in eigenvalues):
                classification = "Positive definite"
            elif eigenvalues and all(value < -1e-8 for value in eigenvalues):
                classification = "Negative definite"
            elif any(value > 1e-8 for value in eigenvalues) and any(value < -1e-8 for value in eigenvalues):
                classification = "Indefinite"
            else:
                classification = "Singular or inconclusive"
        return jsonify({"ok": True, "success": True, "operation": "hessian",
                        "expression": str(expr), "variables": names,
                        "hessian": [[str(H[i, j]) for j in range(len(vars))] for i in range(len(vars))],
                        "eigenvalues": eigenvalues, "classification": classification,
                        "result": {"hessian": [[str(H[i, j]) for j in range(len(vars))] for i in range(len(vars))]},
                        "message": "Hessian calculated successfully."})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/directional-derivative", methods=["POST"])
def api_directional_derivative():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x", "y"])
        expr = parse_expression(data.get("expression", ""), names)
        vars = [symbols(v) for v in names]
        direction = data.get("direction")
        if not isinstance(direction, list) or len(direction) != len(names):
            return json_error("Direction must contain one numeric component per variable.")
        direction_values = []
        for component in direction:
            if not isinstance(component, (int, float)):
                return json_error("Direction components must be numeric.")
            direction_values.append(float(component))
        norm = float(np.linalg.norm(direction_values))
        if norm == 0:
            return json_error("Direction vector cannot be zero.")
        exact_direction = [
            sympify(str(int(component))) if float(component).is_integer() else sympify(str(component))
            for component in direction_values
        ]
        exact_norm = sqrt(sum((component**2 for component in exact_direction)))
        unit = [simplify(component / exact_norm) for component in exact_direction]
        grad = [simplify(diff(expr, variable)) for variable in vars]
        directional = simplify(sum(component * part for component, part in zip(unit, grad)))
        substitutions = parse_point(data.get("point"), vars)
        numerical = numerical_evaluation(directional, substitutions)
        return jsonify({"ok": True, "success": True, "operation": "directional-derivative",
                        "expression": str(expr), "variables": names,
                        "direction": direction_values,
                        "unit_direction": [float(N(component)) for component in unit],
                        "symbolic": str(directional), "numerical": numerical,
                        "message": "Directional derivative calculated successfully."})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/total-differential", methods=["POST"])
def api_total_differential():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x", "y"])
        expr = parse_expression(data.get("expression", ""), names)
        vars = [symbols(v) for v in names]
        differential = simplify(sum(diff(expr, variable) * symbols("d" + str(variable)) for variable in vars))
        substitutions = parse_point(data.get("point"), vars)
        return jsonify({"ok": True, "success": True, "operation": "total-differential",
                        "expression": str(expr), "variables": names,
                        "symbolic": str(differential),
                        "numerical": numerical_evaluation(differential, substitutions),
                        "message": "Total differential calculated successfully."})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/plot", methods=["POST"])
def api_plot():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x"])
        expr = parse_expression(data.get("expression", ""), names)
        variable = symbols(str(data.get("variable", names[0])))
        minimum = float(data.get("minimum", -10))
        maximum = float(data.get("maximum", 10))
        if maximum <= minimum:
            return json_error("Plot maximum must exceed minimum.")
        count = min(int(data.get("count", 200)), 500)
        xs = np.linspace(minimum, maximum, count)
        fn = lambdify([variable], expr, "numpy")
        ys = []
        for x_value in xs:
            try:
                value = float(fn(x_value))
                ys.append(value if np.isfinite(value) else None)
            except Exception:
                ys.append(None)
        return jsonify({"ok": True, "success": True, "x": xs.tolist(), "y": ys})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/surface", methods=["POST"])
def api_surface():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x", "y"])
        if len(names) != 2:
            return json_error("Surface plots require exactly two variables.")
        expr = parse_expression(data.get("expression", ""), names)
        xs = np.linspace(float(data.get("minimum", -5)), float(data.get("maximum", 5)), 41)
        ys = xs.copy()
        fn = lambdify([symbols(names[0]), symbols(names[1])], expr, "numpy")
        z = np.empty((len(xs), len(ys)), dtype=float)
        for i, x_value in enumerate(xs):
            for j, y_value in enumerate(ys):
                try:
                    value = float(fn(x_value, y_value))
                    z[j, i] = value if np.isfinite(value) else np.nan
                except Exception:
                    z[j, i] = np.nan
        return jsonify({"ok": True, "success": True, "x": xs.tolist(), "y": ys.tolist(), "z": z.tolist()})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/taylor", methods=["POST"])
def api_taylor():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x"])
        expr = parse_expression(data.get("expression", ""), names)
        vars = [symbols(v) for v in names]
        point = data.get("point") or {}
        if not isinstance(point, dict):
            return json_error("Taylor point must be a JSON object.")
        substitutions = {}
        for variable in vars:
            if str(variable) not in point:
                raise ValueError("Provide a numerical expansion point for every variable.")
            substitutions[variable] = float(point[str(variable)])
        degree = int(data.get("degree", 2))
        if degree not in (1, 2):
            return json_error("Taylor approximation degree must be 1 or 2.")
        gradient = [diff(expr, variable) for variable in vars]
        approximation = expr.subs(substitutions)
        for variable, partial in zip(vars, gradient):
            approximation += partial.subs(substitutions) * (variable - substitutions[variable])
        if degree == 2:
            H = hessian(expr, vars)
            for i, variable_i in enumerate(vars):
                for j, variable_j in enumerate(vars):
                    coefficient = H[i, j].subs(substitutions) / (2 if i == j else 1)
                    approximation += coefficient * (variable_i - substitutions[variable_i]) * (variable_j - substitutions[variable_j])
        approximation = simplify(approximation)
        return jsonify({"ok": True, "success": True, "operation": "taylor",
                        "expression": str(expr), "variables": names,
                        "point": point, "degree": degree,
                        "symbolic": str(approximation),
                        "message": "Taylor approximation calculated successfully."})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/jacobian", methods=["POST"])
def api_jacobian():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x", "y"])
        components = data.get("components") or []
        if not isinstance(components, list) or not components:
            return json_error("Provide at least one vector component.")
        exprs = [parse_expression(component, names) for component in components]
        vars = [symbols(n) for n in names]
        J = Matrix([[simplify(diff(e, v)) for v in vars] for e in exprs])
        result = [[str(J[i, j]) for j in range(len(vars))] for i in range(len(exprs))]
        determinant = str(simplify(J.det())) if J.rows == J.cols else None
        substitutions = parse_point(data.get("point"), vars)
        numerical_matrix = None
        if substitutions:
            numeric_J = J.subs(substitutions).evalf()
            numerical_matrix = [[str(N(numeric_J[i, j])) for j in range(len(vars))] for i in range(len(exprs))]
        return jsonify({"ok": True, "success": True, "operation": "jacobian",
                        "jacobian": result, "determinant": determinant, "rank": int(J.rank()),
                        "numerical_matrix": numerical_matrix, "variables": names,
                        "result": {"jacobian": result},
                        "message": "Jacobian calculated successfully."})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/math/critical-points", methods=["POST"])
def api_critical_points():
    data = request.get_json(silent=True) or {}
    try:
        names = validate_variable_names(data.get("variables") or ["x", "y"])
        expr = parse_expression(data.get("expression", ""), names)
        vars = [symbols(n) for n in names]
        equations = [diff(expr, v) for v in vars]
        if len(vars) == 1:
            raw = solve(equations[0], vars[0], dict=True)
            points = [p for p in raw if p.get(vars[0]) is not None]
        else:
            raw = solve(equations, vars, dict=True)
            points = raw
        H = hessian(expr, vars)
        classified = []
        for point in points:
            numeric_h = H.subs(point).evalf()
            eigenvalues = []
            for eigenvalue, multiplicity in numeric_h.eigenvals().items():
                eigenvalues.extend([float(N(eigenvalue))] * int(multiplicity))
            if eigenvalues and len(eigenvalues) == len(vars) and all(v > 1e-8 for v in eigenvalues):
                kind = "local minimum"
            elif eigenvalues and len(eigenvalues) == len(vars) and all(v < -1e-8 for v in eigenvalues):
                kind = "local maximum"
            elif any(v > 1e-8 for v in eigenvalues) and any(v < -1e-8 for v in eigenvalues):
                kind = "saddle point"
            else:
                kind = "degenerate or inconclusive"
            classified.append({"point": {str(k): str(v) for k, v in point.items()}, "classification": kind})
        return jsonify({"ok": True, "success": True, "operation": "critical-points",
                        "stationary_points": classified, "gradient_conditions": [str(e) for e in equations],
                        "hessian": [[str(H[i, j]) for j in range(len(vars))] for i in range(len(vars))],
                        "result": {"stationary_points": classified},
                        "message": "Critical-point analysis completed."})
    except (ValueError, TypeError, ZeroDivisionError) as exc:
        return json_error(str(exc))


@app.route("/api/industries/electricity", methods=["POST"])
def electricity():
    data = request.get_json(silent=True) or {}
    appliances = data.get("appliances") or []
    tariff = float(data.get("tariff", 8))
    additional = float(data.get("additional_charges", 0))
    slabs = data.get("slabs") or []
    if not appliances:
        return json_error("Add at least one appliance.")
    try:
        rows = []
        total = 0.0
        for item in appliances:
            watts = float(item["watts"])
            quantity = float(item.get("quantity", 1))
            hours = float(item["hours"])
            days = float(item.get("days", 30))
            if min(watts, quantity, hours, days) < 0:
                raise ValueError("Appliance values cannot be negative.")
            kwh = watts * quantity * hours * days / 1000
            total += kwh
            rows.append({"name": item.get("name", "Appliance"), "kwh": round(kwh, 3)})
        cost = additional
        remaining = total
        if slabs:
            for slab in sorted(slabs, key=lambda s: float(s.get("limit", 0))):
                limit = float(slab["limit"])
                rate = float(slab["rate"])
                used = min(remaining, limit)
                cost += used * rate
                remaining -= used
                if remaining <= 0:
                    break
            if remaining > 0:
                cost += remaining * float(slabs[-1]["rate"])
        else:
            cost += total * tariff
        for row in rows:
            row["contribution"] = round(row["kwh"] / total * 100, 2) if total else 0
        return jsonify({
            "ok": True, "appliances": rows, "total_kwh": round(total, 3),
            "daily_kwh": round(total / float(data.get("days", 30)), 3),
            "monthly_cost": round(cost, 2), "annual_cost": round(cost * 12, 2),
            "marginal_cost": round(tariff, 2),
        })
    except (KeyError, ValueError, TypeError) as exc:
        return json_error(str(exc))


@app.route("/api/industries/water", methods=["POST"])
def water():
    data = request.get_json(silent=True) or {}
    try:
        demand = float(data["demand"])
        supply = float(data["supply"])
        storage = float(data.get("storage", 0))
        cost = float(data.get("cost", 0))
        if min(demand, supply, storage, cost) < 0:
            return json_error("Water values cannot be negative.")
        balance = supply + storage - demand
        allocated = min(demand, supply)
        return jsonify({"ok": True, "demand": demand, "available_supply": supply, "storage": storage,
                        "balance": round(balance, 3), "status": "surplus" if balance >= 0 else "shortage",
                        "allocated": allocated, "expense": round(demand * cost, 2)})
    except (KeyError, ValueError, TypeError) as exc:
        return json_error(str(exc))


@app.route("/api/industries/solar", methods=["POST"])
def solar():
    data = request.get_json(silent=True) or {}
    try:
        capacity = float(data["capacity"])
        generation = float(data["generation"])
        consumption = float(data["consumption"])
        tariff = float(data["tariff"])
        self_pct = float(data.get("self_consumption", 100))
        install = float(data.get("installation_cost", 0))
        if min(capacity, generation, consumption, tariff, install) < 0 or not 0 <= self_pct <= 100:
            return json_error("Check non-negative values and the 0–100% self-consumption range.")
        direct = generation * self_pct / 100
        grid = max(0, consumption - direct)
        monthly_saving = direct * tariff
        solar_contribution = direct / consumption * 100 if consumption else 0
        payback = install / monthly_saving if monthly_saving > 0 else None
        return jsonify({"ok": True, "generation": generation, "direct_use": round(direct, 3),
                        "grid_requirement": round(grid, 3), "bill_difference": round(monthly_saving, 2),
                        "solar_contribution": round(solar_contribution, 2),
                        "payback_months": round(payback * 12, 1) if payback is not None else None})
    except (KeyError, ValueError, TypeError) as exc:
        return json_error(str(exc))


@app.route("/api/industries/business", methods=["POST"])
def business():
    data = request.get_json(silent=True) or {}
    products = data.get("products") or []
    fixed = float(data.get("fixed_cost", 0))
    if not products:
        return json_error("Add at least one product.")
    try:
        rows = []
        revenue = variable = 0
        for p in products:
            price = float(p["price"])
            quantity = float(p["quantity"])
            cost = float(p["variable_cost"])
            if min(price, quantity, cost) < 0:
                raise ValueError("Business values cannot be negative.")
            product_revenue = price * quantity
            product_cost = cost * quantity
            profit = product_revenue - product_cost
            revenue += product_revenue
            variable += product_cost
            rows.append({"name": p.get("name", "Product"), "revenue": round(product_revenue, 2),
                         "cost": round(product_cost, 2), "profit": round(profit, 2),
                         "margin": round(profit / product_revenue * 100, 2) if product_revenue else 0})
        total_cost = fixed + variable
        profit = revenue - total_cost
        return jsonify({"ok": True, "products": rows, "revenue": round(revenue, 2),
                        "variable_cost": round(variable, 2), "fixed_cost": round(fixed, 2),
                        "total_cost": round(total_cost, 2), "profit": round(profit, 2),
                        "profit_margin": round(profit / revenue * 100, 2) if revenue else 0})
    except (KeyError, ValueError, TypeError) as exc:
        return json_error(str(exc))


@app.route("/api/industries/manufacturing", methods=["POST"])
def manufacturing():
    data = request.get_json(silent=True) or {}
    try:
        quantity = float(data["quantity"])
        material_per_unit = float(data["material_per_unit"])
        material_price = float(data["material_price"])
        labour = float(data["labour_cost"])
        machine = float(data["machine_cost"])
        available = float(data.get("available_material", 0))
        capacity = float(data.get("machine_capacity", quantity))
        waste_rate = float(data.get("waste_rate", 0))
        if min(quantity, material_per_unit, material_price, labour, machine, available, capacity, waste_rate) < 0:
            return json_error("Manufacturing values cannot be negative.")
        if waste_rate > 100:
            return json_error("Waste rate cannot exceed 100%.")
        gross_material = quantity * material_per_unit
        consumed = gross_material * (1 + waste_rate / 100)
        cost = consumed * material_price + labour + machine
        utilisation = quantity / capacity * 100 if capacity else 0
        return jsonify({"ok": True, "gross_material": round(gross_material, 3),
                        "material_consumed": round(consumed, 3), "waste": round(consumed - gross_material, 3),
                        "total_cost": round(cost, 2), "cost_per_unit": round(cost / quantity, 2) if quantity else 0,
                        "capacity_utilisation": round(min(utilisation, 100), 2),
                        "material_remaining": round(max(available - consumed, 0), 3),
                        "capacity_feasible": quantity <= capacity and consumed <= available})
    except (KeyError, ValueError, TypeError) as exc:
        return json_error(str(exc))


@app.route("/api/industries/logistics", methods=["POST"])
def logistics():
    data = request.get_json(silent=True) or {}
    supplies = data.get("supply") or []
    demands = data.get("demand") or []
    costs = data.get("cost_matrix") or []
    if not supplies or not demands or len(costs) != len(supplies):
        return json_error("Supply locations, destinations, and a complete cost matrix are required.")
    s = np.array([float(x) for x in supplies])
    d = np.array([float(x) for x in demands])
    c = np.array([[float(v) for v in row] for row in costs], dtype=float)
    if c.shape != (len(s), len(d)):
        return json_error("Cost matrix dimensions do not match supply and demand arrays.")
    from scipy.optimize import linprog
    n = len(s) * len(d)
    objective = c.flatten()
    A_ub = []
    b_ub = []
    for i in range(len(s)):
        row = np.zeros(n)
        row[i * len(d):(i + 1) * len(d)] = 1
        A_ub.append(row)
        b_ub.append(s[i])
    A_eq = []
    b_eq = []
    for j in range(len(d)):
        row = np.zeros(n)
        for i in range(len(s)):
            row[i * len(d) + j] = 1
        A_eq.append(row)
        b_eq.append(d[j])
    result = linprog(objective, A_ub=np.array(A_ub), b_ub=np.array(b_ub),
                     A_eq=np.array(A_eq), b_eq=np.array(b_eq), bounds=(0, None), method="highs")
    if not result.success:
        return jsonify({"ok": False, "error": "The transportation problem is infeasible.", "solver_status": result.message}), 422
    allocations = result.x.reshape(len(s), len(d))
    remaining = s - allocations.sum(axis=1)
    unmet = d - allocations.sum(axis=0)
    destination_cost = (allocations * c).sum(axis=0)
    return jsonify({"ok": True, "total_cost": round(float(result.fun), 2),
                    "allocations": allocations.tolist(), "remaining_supply": remaining.tolist(),
                    "unmet_demand": unmet.tolist(), "cost_by_destination": destination_cost.tolist(),
                    "solver_status": result.message})


@app.route("/api/industries/agriculture", methods=["POST"])
def agriculture():
    data = request.get_json(silent=True) or {}
    try:
        area = float(data["land_area"])
        water = float(data["water"])
        fertilizer = float(data["fertilizer"])
        water_cost = float(data.get("water_cost", 0))
        fertilizer_cost = float(data.get("fertilizer_cost", 0))
        price = float(data.get("crop_price", 0))
        params = data.get("yield_params") or {}
        a = float(params.get("a", 0))
        b = float(params.get("b", 0))
        c = float(params.get("c", 0))
        d = float(params.get("d", 0))
        e = float(params.get("e", 0))
        g = float(params.get("g", 0))
        if min(area, water, fertilizer, water_cost, fertilizer_cost, price) < 0:
            return json_error("Agricultural values cannot be negative.")
        yield_value = (a + b * water + c * fertilizer - d * water**2 - e * fertilizer**2 + g * water * fertilizer) * area
        yield_value = max(0, yield_value)
        costs = water * water_cost + fertilizer * fertilizer_cost
        revenue = yield_value * price
        profit = revenue - costs
        w_eff = yield_value / water if water else None
        return jsonify({"ok": True, "yield": round(yield_value, 3), "water_cost": round(water * water_cost, 2),
                        "fertilizer_cost": round(fertilizer * fertilizer_cost, 2),
                        "resource_cost": round(costs, 2), "revenue": round(revenue, 2),
                        "profit": round(profit, 2), "water_use_efficiency": round(w_eff, 3) if w_eff is not None else None,
                        "marginal_water": round((b - 2*d*water + g*fertilizer)*area, 3),
                        "marginal_fertilizer": round((c - 2*e*fertilizer + g*water)*area, 3),
                        "disclaimer": "Illustrative response model; soil, climate, crop variety, pests, and seasonal variation are omitted."})
    except (KeyError, ValueError, TypeError) as exc:
        return json_error(str(exc))


@app.route("/api/optimise", methods=["POST"])
def optimise():
    data = request.get_json(silent=True) or {}
    names = data.get("variables") or ["x"]
    try:
        expr = parse_expression(data.get("expression", ""), names)
        initial = data.get("initial") or [1.0] * len(names)
        bounds = data.get("bounds")
        variables = [symbols(n) for n in names]
        f = lambdify(variables, expr, "numpy")

        def objective(values):
            return float(f(*values))

        method = "Nelder-Mead" if data.get("method") == "derivative_free" else "SLSQP"
        scipy_bounds = None
        if bounds:
            scipy_bounds = [(float(b[0]), float(b[1])) for b in bounds]
        constraints = []
        for c in data.get("constraints") or []:
            if c.get("type") == "inequality":
                ce = parse_expression(c["expression"], names)
                cf = lambdify(variables, ce, "numpy")
                constraints.append({"type": "ineq", "fun": lambda vals, fn=cf: float(fn(*vals))})
            elif c.get("type") == "equality":
                ce = parse_expression(c["expression"], names)
                cf = lambdify(variables, ce, "numpy")
                constraints.append({"type": "eq", "fun": lambda vals, fn=cf: float(fn(*vals))})
        result = minimize(objective, np.array(initial, dtype=float), method=method,
                          bounds=scipy_bounds, constraints=constraints)
        final_values = [float(v) for v in result.x]
        return jsonify({
            "ok": True, "success": bool(result.success), "status": str(result.message),
            "method": method, "iterations": int(getattr(result, "nit", 0)),
            "initial_objective": round(objective(initial), 6),
            "final_objective": round(objective(final_values), 6),
            "final_values": dict(zip(names, final_values)),
            "initial_values": dict(zip(names, [float(v) for v in initial])),
            "feasible": bool(result.success),
            "warning": "A local optimum is reported; global optimality is not guaranteed.",
        })
    except (ValueError, TypeError) as exc:
        return json_error(str(exc))


@app.route("/api/sensitivity", methods=["POST"])
def sensitivity():
    data = request.get_json(silent=True) or {}
    names = data.get("variables") or ["x"]
    point = data.get("point") or {}
    variation = float(data.get("variation", 10))
    try:
        expr = parse_expression(data.get("expression", ""), names)
        variables = [symbols(n) for n in names]
        fn = lambdify(variables, expr, "numpy")
        base = np.array([float(point.get(n, 1)) for n in names])
        base_value = float(fn(*base))
        rows = []
        for i, name in enumerate(names):
            low = base.copy()
            high = base.copy()
            low[i] *= 1 - variation / 100
            high[i] *= 1 + variation / 100
            low_value = float(fn(*low))
            high_value = float(fn(*high))
            partial = simplify(diff(expr, variables[i]))
            pfn = lambdify(variables, partial, "numpy")
            first = float(pfn(*base))
            normalized = abs(first * base[i] / base_value) if base_value != 0 else 0
            rows.append({"variable": name, "first_order": round(first, 6),
                         "normalized": round(normalized, 6),
                         "low_value": round(low_value, 6), "high_value": round(high_value, 6)})
        rows.sort(key=lambda r: abs(r["normalized"]), reverse=True)
        return jsonify({"ok": True, "baseline": round(base_value, 6),
                        "variation_percent": variation, "sensitivity": rows,
                        "assumption": "Sensitivity is evaluated only at the selected point and model."})
    except (ValueError, TypeError) as exc:
        return json_error(str(exc))


@app.route("/api/scenarios", methods=["POST"])
def scenarios():
    data = request.get_json(silent=True) or {}
    items = data.get("scenarios") or []
    if not items:
        return json_error("Provide at least one scenario.")
    return jsonify({"ok": True, "scenarios": items,
                    "comparison": [{"name": s.get("name", "Scenario"), "inputs": s.get("inputs", {}),
                                    "objective": s.get("objective"), "feasible": s.get("feasible", True)}
                                   for s in items]})


@app.route("/api/forecast", methods=["POST"])
def forecast():
    data = request.get_json(silent=True) or {}
    values = data.get("values")
    periods = int(data.get("periods", 3))
    if not isinstance(values, list) or len(values) < 3:
        return json_error("At least three historical values are required.")
    try:
        y = np.array([float(v) for v in values])
        x = np.arange(len(y))
        coefficients = np.polyfit(x, y, 1)
        fitted = np.polyval(coefficients, x)
        residual = y - fitted
        predictions = np.polyval(coefficients, np.arange(len(y), len(y) + periods))
        mae = float(np.mean(np.abs(residual)))
        rmse = float(np.sqrt(np.mean(residual**2)))
        return jsonify({"ok": True, "method": "Linear regression trend",
                        "fitted": fitted.tolist(), "forecast": predictions.tolist(),
                        "residuals": residual.tolist(), "mae": round(mae, 6),
                        "rmse": round(rmse, 6),
                        "disclaimer": "A basic statistical projection, not a measured frequency or AI prediction."})
    except (ValueError, TypeError) as exc:
        return json_error(str(exc))


@app.route("/api/projects", methods=["GET", "POST"])
def projects():
    if app.config["PUBLIC_DEMO_MODE"]:
        if request.method == "GET":
            return jsonify({"ok": True, "projects": [], "persistence_enabled": False})
        return json_error("Project saving is disabled in this public demo. No user accounts are configured.", 403)
    if request.method == "POST":
        data = request.get_json(silent=True) or {}
        name = (data.get("name") or "").strip()
        industry = (data.get("industry") or "").strip()
        if not name or not industry:
            return json_error("Project name and industry are required.")
        project = Project(name=name, industry=industry, model_name=data.get("model", ""),
                          objective=data.get("objective", "maximize"),
                          expression=data.get("expression", ""),
                          payload=json.dumps(data))
        db.session.add(project)
        db.session.commit()
        return jsonify({"ok": True, "id": project.id})
    return jsonify({"ok": True, "projects": [
        {"id": p.id, "name": p.name, "industry": p.industry, "model": p.model_name,
         "objective": p.objective, "expression": p.expression}
        for p in Project.query.order_by(Project.id.desc()).all()
    ]})


@app.route("/api/projects/<int:project_id>", methods=["GET", "DELETE", "PUT"])
def project_detail(project_id):
    if app.config["PUBLIC_DEMO_MODE"]:
        return json_error("Project storage is disabled in this public demo.", 403)
    project = db.session.get(Project, project_id)
    if not project:
        return json_error("Project not found.", 404)
    if request.method == "DELETE":
        db.session.delete(project)
        db.session.commit()
        return jsonify({"ok": True})
    if request.method == "PUT":
        data = request.get_json(silent=True) or {}
        if data.get("name"):
            project.name = data["name"]
        if data.get("industry"):
            project.industry = data["industry"]
        project.model_name = data.get("model", project.model_name)
        project.objective = data.get("objective", project.objective)
        project.expression = data.get("expression", project.expression)
        project.payload = json.dumps(data)
        db.session.commit()
    return jsonify({"ok": True, "id": project.id, "name": project.name, "industry": project.industry,
                    "model": project.model_name, "objective": project.objective,
                    "expression": project.expression, "payload": json.loads(project.payload)})


@app.route("/api/datasets/upload", methods=["POST"])
def upload_dataset():
    if app.config["PUBLIC_DEMO_MODE"]:
        return json_error("Dataset uploads are disabled in this public demo.", 403)
    file = request.files.get("file")
    if not file or not file.filename:
        return json_error("Choose a CSV or Excel file.")
    filename = secure_filename(file.filename)
    if not filename.lower().endswith((".csv", ".xlsx", ".xls")):
        return json_error("Only CSV and XLSX files are supported.")
    path = os.path.join(app.config["UPLOAD_FOLDER"], filename)
    file.save(path)
    try:
        df = pd.read_csv(path) if filename.lower().endswith(".csv") else pd.read_excel(path)
    except Exception:
        return json_error("Could not read the uploaded dataset.")
    if len(df) > 100000:
        return json_error("Dataset exceeds the 100,000-row limit.")
    dataset = Dataset(name=filename, filename=filename, row_count=len(df))
    db.session.add(dataset)
    db.session.commit()
    missing = int(df.isna().sum().sum())
    invalid = int(sum(pd.to_numeric(df[c], errors="coerce").isna().sum()
                      for c in df.columns if df[c].dtype == "object"))
    return jsonify({"ok": True, "id": dataset.id, "columns": list(df.columns),
                    "preview": df.head(20).fillna("").to_dict(orient="records"),
                    "row_count": len(df), "missing_values": missing, "invalid_values": invalid})


@app.route("/api/reports/pdf", methods=["POST"])
def pdf_report():
    data = request.get_json(silent=True) or {}
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    width, height = A4
    pdf.setTitle("LOADLENS Analysis Report")
    pdf.setFont("Helvetica-Bold", 18)
    pdf.drawString(48, height - 60, "LOADLENS")
    pdf.setFont("Helvetica", 9)
    pdf.drawString(48, height - 78, "Multi-Industry Intelligence & Optimisation Platform")
    y = height - 120
    for label, value in [
        ("Project", data.get("project", "Untitled analysis")),
        ("Industry", data.get("industry", "General")),
        ("Problem", data.get("problem", "Not provided")),
        ("Model", data.get("model", "Not provided")),
        ("Objective", data.get("objective", "Not provided")),
        ("Results", json.dumps(data.get("results", {}), ensure_ascii=False)),
        ("Assumptions", data.get("assumptions", "No assumptions supplied.")),
        ("Limitations", data.get("limitations", "Results depend on supplied inputs and model assumptions.")),
    ]:
        pdf.setFont("Helvetica-Bold", 10)
        pdf.drawString(48, y, label)
        pdf.setFont("Helvetica", 9)
        lines = str(value).replace("\n", " ").split()
        text_line = ""
        y -= 16
        for word in lines:
            candidate = text_line + (" " if text_line else "") + word
            if pdf.stringWidth(candidate, "Helvetica", 9) > width - 96:
                pdf.drawString(48, y, text_line)
                y -= 12
                text_line = word
            else:
                text_line = candidate
        if text_line:
            pdf.drawString(48, y, text_line)
            y -= 24
        if y < 80:
            pdf.showPage()
            y = height - 60
    pdf.save()
    output.seek(0)
    return send_file(output, mimetype="application/pdf", as_attachment=True, download_name="loadlens-report.pdf")


PAGES = {
    "industry-explorer": "Industry Explorer",
    "projects": "My Projects",
    "derivatives": "Derivatives Calculator",
    "mathematical-lab": "Mathematical Lab",
    "gradient-hessian": "Gradient & Hessian",
    "jacobian": "Jacobian Analysis",
    "critical-points": "Critical Point Analysis",
    "problem-builder": "Problem Builder",
    "data-workspace": "Data Workspace",
    "simulation": "Simulation Studio",
    "optimisation": "Optimisation Studio",
    "sensitivity": "Sensitivity & Risk",
    "scenarios": "Scenario Comparison",
    "forecasting": "Forecasting Studio",
    "reports": "Reports & Insights",
    "documentation": "Documentation",
    "settings": "Settings",
}


@app.route("/<page>")
def application_page(page):
    if page in PAGES:
        return render_template("workspace.html", page=page, title=PAGES[page])
    return render_template("dashboard.html"), 404


@app.route("/industry/<industry>")
def industry_page(industry):
    names = {"household": "Household & Resource Management", "business": "Small Business Intelligence",
             "manufacturing": "Manufacturing & Production", "logistics": "Logistics & Supply Chain",
             "agriculture": "Agriculture & Resource Planning"}
    if industry not in names:
        return render_template("dashboard.html"), 404
    return render_template("industry.html", industry=industry, title=names[industry])


@app.errorhandler(404)
def not_found(error):
    return jsonify({"ok": False, "error": "Not found"}), 404


@app.errorhandler(413)
def too_large(error):
    return jsonify({"ok": False, "error": "Uploaded file exceeds the 10 MB limit."}), 413


if __name__ == "__main__":
    app.run(debug=app_env != "production", host="127.0.0.1", port=5000)
