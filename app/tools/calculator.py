import ast
import math
import operator as op

from app.schemas import ToolResult
from app.tools.base import Tool

_OPS = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
        ast.Pow: op.pow, ast.Mod: op.mod, ast.USub: op.neg, ast.UAdd: op.pos}
_FUNCS = {"sqrt": math.sqrt, "log": math.log, "abs": abs, "round": round}


def _ev(n):
    if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)):
        return n.value
    if isinstance(n, ast.BinOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_ev(n.left), _ev(n.right))
    if isinstance(n, ast.UnaryOp) and type(n.op) in _OPS:
        return _OPS[type(n.op)](_ev(n.operand))
    if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _FUNCS:
        return _FUNCS[n.func.id](*[_ev(a) for a in n.args])
    raise ValueError("Unsupported expression")


class Calculator(Tool):
    name = "calculator"
    description = 'Evaluate arithmetic (e.g. growth %, P/E, tax). Input: {"expression": "(120-100)/100*100"}'

    def run(self, expression: str, **_) -> ToolResult:
        try:
            val = _ev(ast.parse(expression.replace(",", "").replace("%", "/100"), mode="eval").body)
            return ToolResult(output=str(val), data={"value": val})
        except Exception as e:
            return ToolResult(ok=False, output=f"ERROR: {e}")
