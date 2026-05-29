"""AST 静态代码校验 —— 安全防护第一关"""

import ast

FORBIDDEN_NODES = {
    ast.Import,
    ast.ImportFrom,
}

FORBIDDEN_BUILTINS = {
    'eval', 'exec', 'compile', 'open',
    '__import__', 'globals', 'locals', 'vars',
    'getattr', 'setattr', 'delattr', 'hasattr',
    'breakpoint', 'memoryview',
    'copyright', 'credits', 'license', 'help',
}

FORBIDDEN_ATTRS = {
    '__class__', '__bases__', '__mro__', '__subclasses__',
    '__globals__', '__code__', '__closure__', '__dict__',
    '__builtins__', '__import__', '__reduce__', '__reduce_ex__',
}

def validate_code(code: str) -> tuple:
    """校验用户代码是否安全，返回 (通过: bool, 错误信息: str)"""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, f"语法错误: {e}"

    for node in ast.walk(tree):
        # 禁止特定 AST 节点类型
        if type(node) in FORBIDDEN_NODES:
            return False, f"不允许使用 import 语句"

        # 禁止危险函数调用
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                if node.func.id in FORBIDDEN_BUILTINS:
                    return False, f"不允许调用 {node.func.id}()"

        # 禁止危险的属性访问（防沙箱逃逸）
        if isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_ATTRS:
                return False, f"不允许访问 .{node.attr}"

        # 限制字符串长度（防内存炸弹）
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if len(node.value) > 10000:
                return False, "字符串过长（超过10000字符）"

    return True, "OK"
