import math
from typing import Any

import sympy as sp

from app.scientific_reasoning.config import get_reasoning_config
from app.scientific_reasoning.engines.symbolic_engine import (
    parse_equation_or_expr,
    parse_safe_expression,
)
from app.scientific_reasoning.exceptions import (
    DivisionByZeroDomainError,
    InvalidMathDomainError,
    MissingParameterError,
    SolverNonConvergenceError,
)


class NumericalEngine:
    """Reproducible numerical evaluation, root finding, and integration engine."""

    def evaluate(self, expr_str: str, values: dict[str, float]) -> float:
        expr = parse_safe_expression(expr_str)
        required = {str(s) for s in expr.free_symbols}
        missing = sorted(required - set(values.keys()))
        if missing:
            raise MissingParameterError(f"Missing numerical values for: {', '.join(missing)}")

        subs_map = {sp.Symbol(k): float(v) for k, v in values.items()}
        try:
            evaluated = expr.subs(subs_map).evalf()
            if evaluated is sp.zoo or evaluated is sp.oo or evaluated is -sp.oo:
                raise DivisionByZeroDomainError()
            if getattr(evaluated, "is_real", True) is False or evaluated.has(sp.I):
                raise InvalidMathDomainError("Evaluation produced a complex/non-real value.")
            val = float(evaluated)
        except (DivisionByZeroDomainError, InvalidMathDomainError):
            raise
        except ZeroDivisionError as exc:
            raise DivisionByZeroDomainError() from exc
        except Exception as exc:
            raise InvalidMathDomainError(f"Numerical evaluation failed: {exc}") from exc

        if not math.isfinite(val):
            raise InvalidMathDomainError("Numerical evaluation produced NaN or infinite value.")
        return val

    def find_root(
        self,
        expr_str: str,
        target: str,
        *,
        initial_guess: float = 1.0,
        bounds: tuple[float, float] | None = None,
        values: dict[str, float] | None = None,
        tolerance: float | None = None,
    ) -> dict[str, Any]:
        cfg = get_reasoning_config()
        tol = tolerance or cfg.default_tolerance
        lhs, rhs = parse_equation_or_expr(expr_str)
        eq_expr = lhs - rhs if rhs is not None else lhs

        subs_map = {sp.Symbol(k): float(v) for k, v in (values or {}).items() if k != target}
        eq_expr = eq_expr.subs(subs_map)
        remaining = {str(s) for s in eq_expr.free_symbols}
        if remaining - {target}:
            missing = sorted(remaining - {target})
            raise MissingParameterError(f"Missing parameter values for root finding: {', '.join(missing)}")

        sym = sp.Symbol(target)
        f = sp.lambdify(sym, eq_expr, modules=["math"])

        # Bisection if bounds bracket a sign change
        if bounds is not None:
            a, b = bounds
            fa, fb = float(f(a)), float(f(b))
            if fa * fb > 0:
                raise InvalidMathDomainError(
                    f"Bounds [{a}, {b}] do not bracket a root (f(a)={fa}, f(b)={fb})."
                )
            iters = 0
            for iters in range(1, cfg.max_iterations + 1):
                mid = (a + b) / 2.0
                fm = float(f(mid))
                if abs(fm) <= tol or (b - a) / 2.0 <= tol:
                    return {
                        "root": mid,
                        "method": "bisection",
                        "converged": True,
                        "iterations": iters,
                        "residual": abs(fm),
                        "tolerance": tol,
                    }
                if fa * fm < 0:
                    b, fb = mid, fm
                else:
                    a, fa = mid, fm
            raise SolverNonConvergenceError("Bisection failed to converge within iteration limit.")

        # Newton-Raphson with symbolic derivative
        df_expr = sp.diff(eq_expr, sym)
        df = sp.lambdify(sym, df_expr, modules=["math"])
        x = float(initial_guess)
        for iters in range(1, cfg.max_iterations + 1):
            try:
                fx = float(f(x))
                dfx = float(df(x))
            except Exception as exc:
                raise InvalidMathDomainError(f"Domain error during Newton iteration: {exc}") from exc
            if abs(fx) <= tol:
                return {
                    "root": x,
                    "method": "newton_raphson",
                    "converged": True,
                    "iterations": iters,
                    "residual": abs(fx),
                    "tolerance": tol,
                }
            if abs(dfx) < 1e-14:
                raise SolverNonConvergenceError("Zero derivative encountered during Newton-Raphson.")
            x_next = x - fx / dfx
            if not math.isfinite(x_next):
                raise SolverNonConvergenceError("Solver diverged to non-finite value.")
            x = x_next

        raise SolverNonConvergenceError("Newton-Raphson failed to converge within iteration limit.")

    def integrate_numerical(
        self,
        expr_str: str,
        wrt: str,
        bounds: tuple[float, float],
        *,
        values: dict[str, float] | None = None,
        steps: int = 200,
    ) -> dict[str, Any]:
        if steps < 2 or steps % 2 != 0:
            steps += 1
        expr = parse_safe_expression(expr_str)
        subs_map = {sp.Symbol(k): float(v) for k, v in (values or {}).items() if k != wrt}
        expr = expr.subs(subs_map)
        remaining = {str(s) for s in expr.free_symbols}
        if remaining - {wrt}:
            raise MissingParameterError(
                f"Missing parameters for integration: {', '.join(sorted(remaining - {wrt}))}"
            )

        sym = sp.Symbol(wrt)
        f = sp.lambdify(sym, expr, modules=["math"])
        a, b = bounds
        h = (b - a) / steps
        try:
            total = float(f(a)) + float(f(b))
            for i in range(1, steps):
                coeff = 4.0 if i % 2 == 1 else 2.0
                total += coeff * float(f(a + i * h))
            result = (h / 3.0) * total
        except Exception as exc:
            raise InvalidMathDomainError(f"Numerical integration failed: {exc}") from exc

        if not math.isfinite(result):
            raise InvalidMathDomainError("Numerical integration produced non-finite result.")
        return {
            "integral": result,
            "method": "composite_simpson",
            "steps": steps,
            "bounds": list(bounds),
        }
