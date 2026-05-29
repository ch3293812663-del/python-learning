"""子进程沙箱执行 —— 极简方案，不修改 builtins，只模拟 input()"""

import subprocess
import tempfile
import os
import sys
import shutil

from .validator import validate_code


def _build_wrapper(code: str, test_input: str) -> str:
    """生成极简包装代码——只替换 input()，不碰 builtins"""
    lines = []
    a = lines.append

    # 在开头替换 input 函数（简单的函数遮蔽，不修改 builtins）
    a("_real_input = input")
    a("_INPUT = " + repr(test_input))
    a("_LINES = _INPUT.split('\\n') if _INPUT else []")
    a("_IDX = 0")
    a("def input(prompt=''):")
    a("    global _IDX")
    a("    if _IDX < len(_LINES):")
    a("        line = _LINES[_IDX]")
    a("        _IDX += 1")
    a("        print(prompt + line)")
    a("        return line")
    a("    raise EOFError('模拟输入已用完')")
    a("")

    # 用户代码
    for line in code.split('\n'):
        a(line.rstrip('\r'))

    return '\n'.join(lines)


def execute_code(code: str, test_input: str = "", timeout: int = 5) -> dict:
    """安全执行用户代码"""
    valid, error_msg = validate_code(code)
    if not valid:
        return {"success": False, "output": "", "error": error_msg}

    wrapped = _build_wrapper(code, test_input)

    tmp_dir = tempfile.mkdtemp(prefix="py_sandbox_")
    tmp_file = os.path.join(tmp_dir, "user_code.py")

    try:
        with open(tmp_file, "w", encoding="utf-8") as f:
            f.write(wrapped)

        result = subprocess.run(
            [sys.executable, tmp_file],
            capture_output=True,
            text=True,
            timeout=timeout,
            cwd=tmp_dir,
            env={"PYTHONPATH": "", "PATH": os.environ.get("PATH", "")},
        )

        output = result.stdout
        if result.stderr:
            stderr_text = result.stderr.strip()
            if stderr_text:
                output += '\n' + stderr_text

        output = output[:102400]

        return {
            "success": result.returncode == 0,
            "output": output.strip(),
            "error": "" if result.returncode == 0 else result.stderr.strip(),
        }

    except subprocess.TimeoutExpired:
        return {"success": False, "output": "", "error": "代码执行超时（超过5秒），请检查是否有死循环"}
    except Exception as e:
        return {"success": False, "output": "", "error": str(e)}
    finally:
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass


def judge_exercise(code: str, exercise: dict) -> dict:
    """判断用户代码是否通过"""
    results = []
    all_passed = True
    first_output = ""

    test_cases = exercise.get("test_cases", [])
    if not test_cases:
        test_cases = [{"input": "", "expected_output": ""}]

    for i, tc in enumerate(test_cases):
        test_input = tc.get("input", "")
        result = execute_code(code, test_input)

        if i == 0:
            first_output = result["output"]

        if not result["success"]:
            results.append({
                "case": i + 1,
                "passed": False,
                "output": result["output"],
                "expected": tc.get("expected_output") or "",
                "error": result["error"],
            })
            all_passed = False
            continue

        actual = result["output"].strip()
        expected = (tc.get("expected_output") or "").strip()
        mode = exercise.get("judge_mode", "exact")

        if mode == "exact":
            passed = actual == expected
        elif mode == "contains":
            keywords = tc.get("expected_output_contains", [])
            passed = all(kw in actual for kw in keywords)
            expected = "包含: " + ", ".join(keywords)
        elif mode == "output_only":
            passed = True
        else:
            passed = actual == expected

        results.append({
            "case": i + 1,
            "passed": passed,
            "output": result["output"],
            "expected": expected,
            "error": "",
        })

        if not passed:
            all_passed = False

    return {
        "passed": all_passed,
        "results": results,
        "overall_output": first_output,
    }
