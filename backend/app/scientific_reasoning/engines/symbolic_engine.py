import ast
from typing import Any

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from app.scientific_reasoning.config import get_reasoning_config
from app.scientific_reasoning.exceptions import (
    InvalidMathExpressionError,
    UnsupportedMathOperationError,
)

_ALLOWED_FUNCS: dict[str, Any] = {
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "exp": sp.exp,
    "log": sp.log,
    "ln": sp.log,
    "sqrt": sp.sqrt,
    "abs": sp.Abs,
    "Abs": sp.Abs,
}

_ALLOWED_CONSTS: dict[str, Any] = {
    "pi": sp.pi,
    "e": sp.E,
}

_ALLOWED_AST_NODES = (
    ast.Expression,
    ast.BinOp,
    ast.UnaryOp,
    ast.Call,
    ast.Name,
    ast.Load,
    ast.Constant,
    ast.Add,
    ast.Sub,
    ast.Mult,
    ast.Div,
    ast.Pow,
    ast.USub,
    ast.UAdd,
)


def validate_safe_ast(expr_str: str) -> None:
    cfg = get_reasoning_config()
    if len(expr_str) > cfg.max_expression_length:
        raise InvalidMathExpressionError(
            f"Expression length exceeds maximum of {cfg.max_expression_length} characters."
        )
    normalized = expr_str.strip().replace("^", "**")
    try:
        tree = ast.parse(normalized, mode="eval")
    except SyntaxError as exc:
        raise InvalidMathExpressionError(f"Syntax error in expression: {exc}") from exc

    symbols: set[str] = set()
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED_AST_NODES):
            raise InvalidMathExpressionError(
                f"Disallowed expression construct: {type(node).__name__}"
            )
        if isinstance(node, ast.Call):
            if not isinstance(node.func, ast.Name) or node.func.id not in _ALLOWED_FUNCS:
                raise InvalidMathExpressionError("Only whitelisted mathematical functions are allowed.")
            if node.keywords:
                raise InvalidMathExpressionError("Keyword arguments are not permitted in expressions.")
        elif isinstance(node, ast.Name):
            if node.id.startswith("_"):
                raise InvalidMathExpressionError("Underscore-prefixed identifiers are not permitted.")
            if node.id not in _ALLOWED_FUNCS and node.id not in _ALLOWED_CONSTS:
                symbols.add(node.id)

    if len(symbols) > cfg.max_symbols:
        raise InvalidMathExpressionError(
            f"Expression references {len(symbols)} symbols, exceeding limit of {cfg.max_symbols}."
        )


def parse_safe_expression(expr_str: str) -> sp.Expr:
    cleaned = expr_str.strip()
    if not cleaned:
        raise InvalidMathExpressionError("Expression cannot be empty.")
    validate_safe_ast(cleaned)
    # Prevent SymPy single-letter singletons (I, E, N, S, Q, O, C) from shadowing scientific variables
    scientific_symbols = {
        sym: sp.Symbol(sym) for sym in ("I", "E", "N", "S", "Q", "O", "C")
    }
    local_dict = {**scientific_symbols, **_ALLOWED_FUNCS, **_ALLOWED_CONSTS}
    try:
        expr = parse_expr(
            cleaned,
            local_dict=local_dict,
            transformations=(
                *standard_transformations,
                implicit_multiplication_application,
                convert_xor,
            ),
            evaluate=True,
        )
        if not isinstance(expr, sp.Basic):
            raise InvalidMathExpressionError("Parsed object is not a valid symbolic expression.")
        return expr
    except InvalidMathExpressionError:
        raise
    except Exception as exc:
        raise InvalidMathExpressionError(f"Unable to parse expression: {exc}") from exc


def parse_equation_or_expr(expr_str: str) -> tuple[sp.Expr, sp.Expr | None]:
    """If '=' is present, returns (lhs, rhs); otherwise returns (expr, None)."""
    if "=" in expr_str:
        parts = expr_str.split("=")
        if len(parts) != 2:
            raise InvalidMathExpressionError("Equations must contain at most one '=' sign.")
        return parse_safe_expression(parts[0]), parse_safe_expression(parts[1])
    return parse_safe_expression(expr_str), None


class SymbolicEngine:
    """Deterministic symbolic algebra, calculus, and linear algebra engine via SymPy."""

    def simplify(self, expr_str: str) -> tuple[str, list[str]]:
        expr = parse_safe_expression(expr_str)
        res = sp.simplify(expr)
        return str(res), [f"Parsed: {expr}", f"Simplified: {res}"]

    def expand(self, expr_str: str) -> tuple[str, list[str]]:
        expr = parse_safe_expression(expr_str)
        res = sp.expand(expr)
        return str(res), [f"Parsed: {expr}", f"Expanded: {res}"]

    def factor(self, expr_str: str) -> tuple[str, list[str]]:
        expr = parse_safe_expression(expr_str)
        res = sp.factor(expr)
        return str(res), [f"Parsed: {expr}", f"Factored: {res}"]

    def differentiate(self, expr_str: str, wrt: str) -> tuple[str, list[str]]:
        expr = parse_safe_expression(expr_str)
        sym = sp.Symbol(wrt)
        deriv = sp.diff(expr, sym)
        return str(deriv), [f"d/d({wrt}) [{expr}] = {deriv}"]

    def integrate(
        self, expr_str: str, wrt: str, bounds: tuple[float, float] | None = None
    ) -> tuple[str, list[str]]:
        expr = parse_safe_expression(expr_str)
        sym = sp.Symbol(wrt)
        if bounds is not None:
            res = sp.integrate(expr, (sym, bounds[0], bounds[1]))
            return str(res), [f"Definite integral over [{bounds[0]}, {bounds[1]}] = {res}"]
        res = sp.integrate(expr, sym)
        if res.has(sp.Integral):
            raise UnsupportedMathOperationError(
                f"No closed-form symbolic antiderivative found for '{expr}'."
            )
        return str(res), [f"Indefinite integral wrt {wrt} = {res}"]

    def solve_equation(self, expr_str: str, target: str) -> tuple[list[str], list[str]]:
        lhs, rhs = parse_equation_or_expr(expr_str)
        eq_expr = lhs - rhs if rhs is not None else lhs
        sym = sp.Symbol(target)
        solutions = sp.solve(eq_expr, sym)
        if not isinstance(solutions, list):
            solutions = [solutions]
        verified: list[str] = []
        steps = [f"Solving {eq_expr} = 0 for {target}"]
        for sol in solutions:
            residual = sp.simplify(eq_expr.subs(sym, sol))
            verified.append(str(sol))
            steps.append(f"Candidate {target} = {sol}; residual = {residual}")
        return verified, steps

    def solve_linear_system(
        self, matrix_a: list[list[float]], vector_b: list[float]
    ) -> dict[str, Any]:
        mat = sp.Matrix(matrix_a)
        vec = sp.Matrix(vector_b)
        if mat.rows != vec.rows:
            raise InvalidMathExpressionError("Matrix row count must match vector length.")
        det = mat.det() if mat.is_square else None
        rank = mat.rank()
        if mat.is_square and det == 0:
            raise UnsupportedMathOperationError("Linear system matrix is singular (det = 0).")
        sol = mat.LUsolve(vec)
        return {
            "solution": [float(v) for v in sol],
            "determinant": float(det) if det is not None else None,
            "rank": int(rank),
        }
