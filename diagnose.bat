@echo off
echo ========== 诊断测试 ==========
echo.

python -c "
import sys
sys.path.insert(0, 'C:/Users/32938/python_learning_app')
from sandbox.executor import execute_code, judge_exercise

exercise = {
    'id': 'ex-2-2-1',
    'judge_mode': 'contains',
    'test_cases': [{
        'input': '',
        'expected_output_contains': ['2025', 'int'],
        'expected_output': ''
    }]
}

code = 'year = 2025\nprint(year)\nprint(type(year))'

# ===== 第1步：直接执行 =====
print('=== 步骤1: 直接执行 ===')
result = execute_code(code, '')
output = result['output']
print('输出repr:', repr(output))
print('输出hex:', output.encode('utf-8').hex())
print('输出长度:', len(output))
print('前10字符hex:', output[:10].encode('utf-8').hex())
print()

# ===== 第2步：逐字符检查 =====
print('=== 步骤2: 逐字符检查 ===')
print('字符  码点  hex     类型')
for i, ch in enumerate(output):
    cp = ord(ch)
    hex_cp = hex(cp)
    cat = '空格' if ch == ' ' else ('换行' if ch == '\n' else ('回车' if ch == '\r' else ''))
    print(f'[{i:3d}] U+{cp:04X} 0x{cp:02x} {repr(ch):>8s} {cat}')
    if i > 30:
        print('... (截断)')
        break
print()

# ===== 第3步：检查子串 =====
print('=== 步骤3: 子串检查 ===')
for kw in ['2025', 'int', 'class', '<']:
    idx = output.find(kw)
    found = kw in output
    print(f'  \"{kw}\"  在输出中: {found}  位置: {idx}')
print()

# ===== 第4步：判题 =====
print('=== 步骤4: 判题结果 ===')
judge = judge_exercise(code, exercise)
print('passed:', judge['passed'])
for r in judge['results']:
    print(f'  case {r[\"case\"]}: passed={r[\"passed\"]}')
"
pause
