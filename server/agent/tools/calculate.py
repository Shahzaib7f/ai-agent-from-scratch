import ast
import math
import operator

from pydantic import BaseModel, Field

from agent.tools.tool import Tool


class CalculateArgs(BaseModel):
    expression: str = Field(
        min_length=1,
        description="A mathematical expression using numbers and arithmetic operators",
    )


_BINARY_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _evaluate(node: ast.expr) -> int | float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        if isinstance(node.value, bool):
            raise ValueError("Boolean values are not supported.")
        return node.value

    if isinstance(node, ast.UnaryOp) and type(node.op) in _UNARY_OPERATORS:
        value = _evaluate(node.operand)
        return _UNARY_OPERATORS[type(node.op)](value)

    if isinstance(node, ast.BinOp) and type(node.op) in _BINARY_OPERATORS:
        left = _evaluate(node.left)
        right = _evaluate(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Exponents must be between -1000 and 1000.")
        return _BINARY_OPERATORS[type(node.op)](left, right)

    raise ValueError("Only numeric arithmetic expressions are supported.")


def calculate(args: CalculateArgs) -> str:
    expression = args.expression.strip()
    if len(expression) > 200:
        return "Calculation failed: expression is too long."

    try:
        result = _evaluate(ast.parse(expression, mode="eval").body)
        if isinstance(result, int) and result.bit_length() > 4096:
            return "Calculation failed: result is too large."
        if isinstance(result, float) and not math.isfinite(result):
            return "Calculation failed: result is not finite."
        return str(result)
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError, OverflowError) as error:
        return f"Calculation failed: {error}"


calculate_tool = Tool(
    name="calculate",
    description=(
        "Calculate a mathematical expression using numbers and arithmetic "
        "operators. Use this for accurate calculations instead of estimating."
    ),
    args=CalculateArgs,
    execute=calculate,
)
