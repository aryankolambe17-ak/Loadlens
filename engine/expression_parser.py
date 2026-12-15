import ast
import math
from dataclasses import dataclass

import sympy as sp


class ExpressionValidationError(ValueError):
    pass


FUNCTIONS = {
    "abs": sp.Abs,
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "asin": sp.asin,
    "acos": sp.acos,
    "atan": sp.atan,
    "sinh": sp.sinh,
    "cosh": sp.cosh,
    "tanh": sp.tanh,
    "exp": sp.exp,
    "log": sp.log,
    "ln": sp.log,
    "sqrt": sp.sqrt,
}
CONSTANTS = {"pi": sp.pi, "e": sp.E}
BINARY_OPERATORS = {
    ast.Add: sp.Add,
    ast.Sub: lambda left, right: left - right,
    ast.Mult: sp.Mul,
    ast.Div: sp.Mul,
    ast.Pow: sp.Pow,
    ast.Mod: sp.Mod,
}
UNARY_OPERATORS = {ast.UAdd: lambda value: value, ast.USub: lambda value: -value}


@dataclass(frozen=True)
class ParsedExpression:
    expression: sp.Expr
    variables: tuple[sp.Symbol, ...]
    source: str


def _validate_identifier(name):
    if not name.isidentifier() or name.startswith("_"):
        raise ExpressionValidationError(f"Invalid variable name: {name}")
    if name in FUNCTIONS or name in CONSTANTS:
        raise ExpressionValidationError(f"{name} is reserved")


def _build(node, symbols):
    if isinstance(node, ast.Expression):
        return _build(node.body, symbols)
    if isinstance(node, ast.Constant):
        if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
            raise ExpressionValidationError("Only numeric constants are supported")
        return sp.Float(node.value) if isinstance(node.value, float) else sp.Integer(node.value)
    if isinstance(node, ast.Name):
        if node.id in CONSTANTS:
            return CONSTANTS[node.id]
        if node.id not in symbols:
            raise ExpressionValidationError(f"Undefined variable: {node.id}")
        return symbols[node.id]
    if isinstance(node, ast.BinOp):
        if type(node.op) not in BINARY_OPERATORS:
            raise ExpressionValidationError("Unsupported binary operator")
        left = _build(node.left, symbols)
        right = _build(node.right, symbols)
        if isinstance(node.op, ast.Div):
            return left / right
        return BINARY_OPERATORS[type(node.op)](left, right)
    if isinstance(node, ast.UnaryOp):
        if type(node.op) not in UNARY_OPERATORS:
            raise ExpressionValidationError("Unsupported unary operator")
        return UNARY_OPERATORS[type(node.op)](_build(node.operand, symbols))
    if isinstance(node, ast.Call):
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS:
            raise ExpressionValidationError("Unsupported function")
        if node.keywords or len(node.args) != 1:
            raise ExpressionValidationError("Functions require exactly one argument")
        return FUNCTIONS[node.func.id](_build(node.args[0], symbols))
    raise ExpressionValidationError(f"Unsupported expression element: {type(node).__name__}")


def parse_expression(source, variable_names=None):
    if not isinstance(source, str) or not source.strip():
        raise ExpressionValidationError("An expression is required")
    source = source.strip().replace("^", "**")
    try:
        tree = ast.parse(source, mode="eval")
    except SyntaxError as exc:
        raise ExpressionValidationError("Invalid mathematical syntax") from exc

    if variable_names is None:
        names = sorted(
            {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
            - set(FUNCTIONS)
            - set(CONSTANTS)
        )
    else:
        names = []
        for name in variable_names:
            _validate_identifier(name)
            if name not in names:
                names.append(name)
    symbols = {name: sp.Symbol(name, real=True) for name in names}
    expression = _build(tree, symbols)
    if expression.has(sp.zoo, sp.nan, sp.oo, -sp.oo):
        raise ExpressionValidationError("The expression contains an unsupported infinite value")
    return ParsedExpression(expression, tuple(symbols[name] for name in names), source)


def numeric_evaluate(expression, values):
    substitutions = {
        symbol: values[str(symbol)]
        for symbol in expression.free_symbols
        if str(symbol) in values
    }
    if expression.free_symbols - set(substitutions):
        missing = sorted(str(symbol) for symbol in expression.free_symbols - set(substitutions))
        raise ExpressionValidationError(f"Missing values for: {', '.join(missing)}")
    try:
        result = complex(sp.N(expression.subs(substitutions)))
    except (TypeError, ValueError, ZeroDivisionError) as exc:
        raise ExpressionValidationError("Expression is undefined at the supplied values") from exc
    if abs(result.imag) > 1e-9:
        raise ExpressionValidationError("Expression returned a complex value")
    if not math.isfinite(result.real):
        raise ExpressionValidationError("Expression returned a non-finite value")
    return result.real

