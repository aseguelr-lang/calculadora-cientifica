"""Evaluador seguro de expresiones matemáticas.

No usa eval(): la expresión se convierte en un árbol AST de Python y solo se
recorren los nodos permitidos (números, operadores aritméticos, llamadas a
funciones de una lista blanca y constantes conocidas).
"""

from __future__ import annotations

import ast
import math
import operator
import re
from dataclasses import dataclass
from typing import Callable

MAX_EXPRESSION_LENGTH = 500
MAX_AST_NODES = 300
MAX_EXPONENT = 10_000
MAX_FACTORIAL = 170  # 171! desborda un float
SIGNIFICANT_DIGITS = 12


class CalculationError(ValueError):
    """Error de cálculo con un mensaje apto para mostrar al usuario."""


@dataclass(frozen=True)
class FunctionInfo:
    name: str
    description: str
    example: str


# --------------------------------------------------------------------------- #
# Funciones y constantes permitidas
# --------------------------------------------------------------------------- #

def _factorial(x: float) -> float:
    if x < 0 or x != int(x):
        raise CalculationError("El factorial solo está definido para enteros no negativos")
    if x > MAX_FACTORIAL:
        raise CalculationError(f"El factorial máximo admitido es {MAX_FACTORIAL}!")
    return float(math.factorial(int(x)))


def _log(x: float, base: float | None = None) -> float:
    if base is None:
        return math.log10(x)
    return math.log(x, base)


def _nroot(x: float, n: float) -> float:
    if n == 0:
        raise CalculationError("El índice de la raíz no puede ser 0")
    if x < 0:
        if n == int(n) and int(n) % 2 == 1:
            return -((-x) ** (1 / n))
        raise CalculationError("Raíz par de un número negativo")
    return x ** (1 / n)


def _combinations(n: float, k: float) -> float:
    if n != int(n) or k != int(k) or n < 0 or k < 0:
        raise CalculationError("nCr requiere enteros no negativos")
    return float(math.comb(int(n), int(k)))


def _permutations(n: float, k: float) -> float:
    if n != int(n) or k != int(k) or n < 0 or k < 0:
        raise CalculationError("nPr requiere enteros no negativos")
    return float(math.perm(int(n), int(k)))


CONSTANTS: dict[str, float] = {
    "pi": math.pi,
    "e": math.e,
    "tau": math.tau,
    "phi": (1 + math.sqrt(5)) / 2,
}

TRIG = {"sin", "cos", "tan"}
INVERSE_TRIG = {"asin", "acos", "atan"}

FUNCTIONS: dict[str, Callable[..., float]] = {
    # Trigonometría (el modo de ángulo se aplica en _call)
    "sin": math.sin,
    "cos": math.cos,
    "tan": math.tan,
    "asin": math.asin,
    "acos": math.acos,
    "atan": math.atan,
    # Hiperbólicas
    "sinh": math.sinh,
    "cosh": math.cosh,
    "tanh": math.tanh,
    "asinh": math.asinh,
    "acosh": math.acosh,
    "atanh": math.atanh,
    # Logaritmos y exponenciales
    "ln": math.log,
    "log": _log,
    "log2": math.log2,
    "exp": math.exp,
    # Raíces y potencias
    "sqrt": math.sqrt,
    "cbrt": lambda x: _nroot(x, 3),
    "root": _nroot,
    "pow": math.pow,
    # Otras
    "abs": abs,
    "fact": _factorial,
    "floor": math.floor,
    "ceil": math.ceil,
    "round": round,
    "nCr": _combinations,
    "nPr": _permutations,
}

FUNCTION_CATALOG: list[FunctionInfo] = [
    FunctionInfo("sin(x)", "Seno", "sin(30)"),
    FunctionInfo("cos(x)", "Coseno", "cos(60)"),
    FunctionInfo("tan(x)", "Tangente", "tan(45)"),
    FunctionInfo("asin(x)", "Arcoseno", "asin(0.5)"),
    FunctionInfo("acos(x)", "Arcocoseno", "acos(0.5)"),
    FunctionInfo("atan(x)", "Arcotangente", "atan(1)"),
    FunctionInfo("sinh(x)", "Seno hiperbólico", "sinh(1)"),
    FunctionInfo("cosh(x)", "Coseno hiperbólico", "cosh(1)"),
    FunctionInfo("tanh(x)", "Tangente hiperbólica", "tanh(1)"),
    FunctionInfo("ln(x)", "Logaritmo natural", "ln(e)"),
    FunctionInfo("log(x)", "Logaritmo base 10", "log(1000)"),
    FunctionInfo("log(x, b)", "Logaritmo en base b", "log(8, 2)"),
    FunctionInfo("log2(x)", "Logaritmo base 2", "log2(1024)"),
    FunctionInfo("exp(x)", "e elevado a x", "exp(2)"),
    FunctionInfo("sqrt(x) / √x", "Raíz cuadrada", "√16"),
    FunctionInfo("cbrt(x)", "Raíz cúbica", "cbrt(27)"),
    FunctionInfo("root(x, n)", "Raíz n-ésima", "root(32, 5)"),
    FunctionInfo("x^y", "Potencia", "2^10"),
    FunctionInfo("x!", "Factorial", "5!"),
    FunctionInfo("abs(x)", "Valor absoluto", "abs(-7)"),
    FunctionInfo("floor(x) / ceil(x)", "Redondeo hacia abajo / arriba", "floor(2.7)"),
    FunctionInfo("round(x, n)", "Redondeo a n decimales", "round(3.14159, 2)"),
    FunctionInfo("nCr(n, k)", "Combinaciones", "nCr(5, 2)"),
    FunctionInfo("nPr(n, k)", "Permutaciones", "nPr(5, 2)"),
    FunctionInfo("x mod y", "Resto de la división", "17 mod 5"),
    FunctionInfo("pi, e, tau, phi", "Constantes", "2π"),
]

_BIN_OPS: dict[type, Callable[[float, float], float]] = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}

_UNARY_OPS: dict[type, Callable[[float], float]] = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


# --------------------------------------------------------------------------- #
# Preprocesado: notación de calculadora -> sintaxis de Python
# --------------------------------------------------------------------------- #

_SYMBOLS = {
    "×": "*",
    "·": "*",
    "÷": "/",
    "−": "-",
    "^": "**",
    "π": "pi",
    "τ": "tau",
    "φ": "phi",
    ",": ",",
}

_TOKEN = re.compile(
    r"\s*(?:"
    r"(?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?)"
    r"|(?P<name>[A-Za-z_]\w*)"
    r"|(?P<op>\*\*|.)"
    r")"
)


def _insert_implicit_multiplication(expr: str) -> str:
    """Agrega `*` en casos como 2pi, 3(4), (1+2)(3), 2sqrt(9), pi e."""
    tokens: list[tuple[str, str]] = []
    pos = 0
    expr = expr.strip()
    while pos < len(expr):
        match = _TOKEN.match(expr, pos)
        if not match or match.end() == pos:
            break
        pos = match.end()
        kind = match.lastgroup or "op"
        tokens.append((kind, match.group(kind)))

    out: list[str] = []
    prev: tuple[str, str] | None = None
    for kind, text in tokens:
        if prev is not None:
            p_kind, p_text = prev
            prev_is_value = (
                p_kind == "num"
                or p_text == ")"
                or (p_kind == "name" and p_text not in FUNCTIONS)
            )
            cur_starts_value = kind == "name" or text == "("
            if prev_is_value and cur_starts_value:
                out.append("*")
            elif p_text == ")" and kind == "num":
                out.append("*")
        out.append(text)
        prev = (kind, text)
    return " ".join(out)


def _replace_factorials(expr: str) -> str:
    """Convierte `x!` en `fact(x)`, donde x es un número, un nombre o (...)."""
    result = expr
    while "!" in result:
        idx = result.index("!")
        if idx == 0:
            raise CalculationError("Factorial sin operando")
        j = idx - 1
        while j >= 0 and result[j] == " ":
            j -= 1
        if j < 0:
            raise CalculationError("Factorial sin operando")
        if result[j] == ")":
            depth = 0
            k = j
            while k >= 0:
                if result[k] == ")":
                    depth += 1
                elif result[k] == "(":
                    depth -= 1
                    if depth == 0:
                        break
                k -= 1
            if k < 0:
                raise CalculationError("Paréntesis desbalanceados")
            # Incluye el nombre de función si lo hay: sqrt(9)!
            while k > 0 and (result[k - 1].isalnum() or result[k - 1] == "_"):
                k -= 1
            start = k
        else:
            k = j
            while k >= 0 and (result[k].isalnum() or result[k] in "._"):
                k -= 1
            start = k + 1
            if start > j:
                raise CalculationError("Factorial sin operando")
        operand = result[start : j + 1]
        result = f"{result[:start]}fact({operand}){result[idx + 1:]}"
    return result


def _replace_roots(expr: str) -> str:
    """Convierte `√x` y `√(…)` en `sqrt(...)`."""
    pattern = re.compile(r"√\s*(\d+(?:\.\d+)?|[A-Za-z_]\w*)")
    expr = pattern.sub(lambda m: f"sqrt({m.group(1)})", expr)
    return expr.replace("√", "sqrt")


def preprocess(expression: str) -> str:
    expr = expression.strip()
    for symbol, replacement in _SYMBOLS.items():
        expr = expr.replace(symbol, replacement)
    expr = re.sub(r"\bmod\b", "%", expr)
    expr = _replace_roots(expr)
    expr = _replace_factorials(expr)
    return _insert_implicit_multiplication(expr)


# --------------------------------------------------------------------------- #
# Evaluación
# --------------------------------------------------------------------------- #

class _Evaluator:
    def __init__(self, angle_mode: str, ans: float | None):
        self.degrees = angle_mode == "deg"
        self.ans = ans

    def visit(self, node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return self.visit(node.body)

        if isinstance(node, ast.Constant):
            if isinstance(node.value, bool) or not isinstance(node.value, (int, float)):
                raise CalculationError("Solo se admiten números")
            return float(node.value)

        if isinstance(node, ast.Name):
            if node.id in CONSTANTS:
                return CONSTANTS[node.id]
            if node.id == "ans":
                if self.ans is None:
                    raise CalculationError("Aún no hay un resultado anterior (ans)")
                return self.ans
            if node.id in FUNCTIONS:
                raise CalculationError(f"Falta el paréntesis en {node.id}(…)")
            raise CalculationError(f"Nombre desconocido: {node.id}")

        if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPS:
            return _UNARY_OPS[type(node.op)](self.visit(node.operand))

        if isinstance(node, ast.BinOp) and type(node.op) in _BIN_OPS:
            left = self.visit(node.left)
            right = self.visit(node.right)
            if isinstance(node.op, ast.Pow):
                if abs(right) > MAX_EXPONENT:
                    raise CalculationError("Exponente demasiado grande")
                if left < 0 and right != int(right):
                    raise CalculationError("Potencia fraccionaria de un número negativo")
            if isinstance(node.op, (ast.Div, ast.Mod)) and right == 0:
                raise CalculationError("División por cero")
            return _BIN_OPS[type(node.op)](left, right)

        if isinstance(node, ast.Call):
            return self._call(node)

        raise CalculationError("Expresión no válida")

    def _call(self, node: ast.Call) -> float:
        if not isinstance(node.func, ast.Name) or node.func.id not in FUNCTIONS:
            name = getattr(node.func, "id", "?")
            raise CalculationError(f"Función desconocida: {name}")
        if node.keywords:
            raise CalculationError("No se admiten argumentos con nombre")

        name = node.func.id
        args = [self.visit(arg) for arg in node.args]

        if name in TRIG and len(args) == 1:
            x = math.radians(args[0]) if self.degrees else args[0]
            if name == "tan" and math.isclose(math.cos(x), 0.0, abs_tol=1e-15):
                raise CalculationError("Tangente indefinida para ese ángulo")
            result = FUNCTIONS[name](x)
            # Limpia el ruido de coma flotante: sin(180°) da 1.2e-16 en vez de 0
            return 0.0 if abs(result) < 1e-15 else result

        if name == "round" and len(args) == 2:
            return float(round(args[0], int(args[1])))

        try:
            result = FUNCTIONS[name](*args)
        except TypeError:
            raise CalculationError(f"Número de argumentos incorrecto para {name}()") from None

        if name in INVERSE_TRIG and self.degrees:
            result = math.degrees(result)
        return float(result)


def _format(value: float) -> str:
    if value == 0:
        return "0"
    formatted = f"{value:.{SIGNIFICANT_DIGITS}g}"
    if "e" in formatted:
        mantissa, exponent = formatted.split("e")
        return f"{mantissa}e{int(exponent)}"
    return formatted


def evaluate(expression: str, angle_mode: str = "deg", ans: float | None = None) -> tuple[float, str]:
    """Evalúa la expresión y devuelve (valor, valor_formateado)."""
    if not expression or not expression.strip():
        raise CalculationError("La expresión está vacía")
    if len(expression) > MAX_EXPRESSION_LENGTH:
        raise CalculationError(f"La expresión supera los {MAX_EXPRESSION_LENGTH} caracteres")
    if angle_mode not in ("deg", "rad"):
        raise CalculationError("El modo de ángulo debe ser 'deg' o 'rad'")

    python_expr = preprocess(expression)

    try:
        tree = ast.parse(python_expr, mode="eval")
    except SyntaxError:
        raise CalculationError("Sintaxis no válida") from None

    if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
        raise CalculationError("La expresión es demasiado compleja")

    try:
        value = _Evaluator(angle_mode, ans).visit(tree)
    except CalculationError:
        raise
    except ZeroDivisionError:
        raise CalculationError("División por cero") from None
    except OverflowError:
        raise CalculationError("El resultado es demasiado grande") from None
    except ValueError:
        raise CalculationError("Valor fuera del dominio de la función") from None
    except RecursionError:
        raise CalculationError("La expresión es demasiado compleja") from None

    if isinstance(value, complex) or math.isnan(value):
        raise CalculationError("Resultado no definido")
    if math.isinf(value):
        raise CalculationError("El resultado es demasiado grande")

    # Redondea a 12 cifras significativas: 0.1 + 0.2 -> 0.3
    rounded = float(f"{value:.{SIGNIFICANT_DIGITS}g}")
    return rounded, _format(rounded)
