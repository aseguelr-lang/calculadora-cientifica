import pytest

from app.evaluator import CalculationError, evaluate


@pytest.mark.parametrize(
    ("expression", "expected"),
    [
        ("2+3*4", "14"),
        ("2^10", "1024"),
        ("0.1+0.2", "0.3"),
        ("-2^2", "-4"),
        ("2^-1", "0.5"),
        ("3×4÷2", "6"),
        ("17 mod 5", "2"),
        ("√16", "4"),
        ("√(9+16)", "5"),
        ("cbrt(-27)", "-3"),
        ("root(32, 5)", "2"),
        ("5!", "120"),
        ("(2+1)!", "6"),
        ("log(1000)", "3"),
        ("log2(8)", "3"),
        ("log(8, 2)", "3"),
        ("ln(e)", "1"),
        ("2π", "6.28318530718"),
        ("2(3+4)", "14"),
        ("(1+2)(3+4)", "21"),
        ("1e5+1", "100001"),
        ("nCr(5, 2)", "10"),
        ("nPr(5, 2)", "20"),
        ("round(3.14159, 2)", "3.14"),
        ("10^20", "1e20"),
    ],
)
def test_basic_expressions(expression, expected):
    assert evaluate(expression)[1] == expected


@pytest.mark.parametrize(
    ("expression", "expected"),
    [("sin(30)", 0.5), ("cos(90)", 0), ("sin(180)", 0), ("tan(45)", 1), ("asin(0.5)", 30)],
)
def test_degrees(expression, expected):
    assert evaluate(expression, "deg")[0] == pytest.approx(expected)


def test_radians():
    assert evaluate("sin(pi)", "rad")[0] == 0
    assert evaluate("cos(0)", "rad")[0] == 1


def test_ans():
    assert evaluate("ans*2", ans=21)[0] == 42


@pytest.mark.parametrize(
    "expression",
    [
        "1/0",
        "9^9^9",
        "171!",
        "sqrt(-1)",
        "tan(90)",
        "__import__('os')",
        "(1).__class__",
        "x+1",
        "sin",
        "2**",
        "ans",
        "[1, 2]",
        "lambda: 1",
        "",
        "1" * 501,
    ],
)
def test_invalid_expressions(expression):
    with pytest.raises(CalculationError):
        evaluate(expression)
