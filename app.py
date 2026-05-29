"""Python 语法学习网页工具 —— Flask 主应用"""

import os
import json
import sqlite3
from flask import Flask, render_template, request, jsonify, redirect, url_for, session

from sandbox.executor import judge_exercise

app = Flask(__name__)
app.secret_key = "python_learning_secret_2026"

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
LESSONS_DIR = os.path.join(BASE_DIR, "lessons")
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "progress.db")

# ========== 数据库 ==========

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    os.makedirs(DATA_DIR, exist_ok=True)
    conn = get_db()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS progress (
            lesson_id TEXT PRIMARY KEY,
            status TEXT NOT NULL DEFAULT 'locked',
            completed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exercise_id TEXT NOT NULL,
            user_code TEXT NOT NULL,
            passed BOOLEAN NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # 确保第一课是解锁的
    conn.execute("INSERT OR IGNORE INTO progress (lesson_id, status) VALUES (?, 'unlocked')", ("1-1",))
    conn.commit()
    conn.close()

def get_progress():
    conn = get_db()
    rows = conn.execute("SELECT lesson_id, status FROM progress").fetchall()
    conn.close()
    return {row["lesson_id"]: row["status"] for row in rows}

def unlock_next(lesson_id):
    """完成当前课后解锁下一课"""
    conn = get_db()
    conn.execute(
        "INSERT OR REPLACE INTO progress (lesson_id, status) VALUES (?, 'completed')",
        (lesson_id,)
    )
    # 解析 lesson_id (如 "3-2")
    parts = lesson_id.split("-")
    stage = int(parts[0])
    lesson_num = int(parts[1])

    # 加载同 stage 的课程，找下一课
    stage_data = load_stage(stage)
    if stage_data:
        lessons = stage_data.get("lessons", [])
        next_lesson = None
        found_current = False
        for l in lessons:
            if found_current:
                next_lesson = l
                break
            if l["id"] == lesson_id:
                found_current = True

        if next_lesson:
            conn.execute(
                "INSERT OR IGNORE INTO progress (lesson_id, status) VALUES (?, 'unlocked')",
                (next_lesson["id"],)
            )
        else:
            # 当前 stage 完成，解锁下一 stage 的第一课
            next_stage_data = load_stage(stage + 1)
            if next_stage_data:
                first_id = next_stage_data["lessons"][0]["id"]
                conn.execute(
                    "INSERT OR IGNORE INTO progress (lesson_id, status) VALUES (?, 'unlocked')",
                    (first_id,)
                )

    conn.commit()
    conn.close()

def save_attempt(exercise_id, user_code, passed):
    conn = get_db()
    conn.execute(
        "INSERT INTO attempts (exercise_id, user_code, passed) VALUES (?, ?, ?)",
        (exercise_id, user_code, passed)
    )
    conn.commit()
    conn.close()

# ========== 课程加载 ==========

def load_stage(stage_num):
    """加载指定阶段的课程 JSON"""
    filepath = os.path.join(LESSONS_DIR, f"stage_{stage_num:02d}.json")
    if os.path.exists(filepath):
        with open(filepath, "r", encoding="utf-8") as f:
            return json.load(f)
    return None

def load_all_stages():
    """加载所有阶段的元信息（目录用）"""
    stages = []
    for i in range(1, 15):
        data = load_stage(i)
        if data:
            stages.append({
                "id": data["stage_id"],
                "title": data["stage_title"],
                "lessons": [
                    {"id": l["id"], "title": l["title"]}
                    for l in data.get("lessons", [])
                ],
                "has_merge": bool(data.get("merge_exercises")),
            })
    return stages

# ========== 初始化 ==========
init_db()

# ========== 路由 ==========

@app.route("/")
def index():
    stages = load_all_stages()
    progress = get_progress()
    # 统计完成数
    completed = sum(1 for v in progress.values() if v == "completed")
    total = sum(len(s["lessons"]) for s in stages)
    return render_template("index.html", stages=stages, progress=progress,
                           completed=completed, total=total, admin=session.get("admin", False))

@app.route("/lesson/<lesson_id>")
def lesson(lesson_id):
    # 找到该课属于哪个 stage
    stage_num = int(lesson_id.split("-")[0])
    stage_data = load_stage(stage_num)
    if not stage_data:
        return "课程不存在", 404

    # 找具体课程
    current_lesson = None
    for l in stage_data.get("lessons", []):
        if l["id"] == lesson_id:
            current_lesson = l
            break

    if not current_lesson:
        return "课程不存在", 404

    progress = get_progress()
    status = progress.get(lesson_id, "locked")
    if status == "locked":
        return redirect(url_for("index"))

    # 获取所有阶段（目录用）
    stages = load_all_stages()

    # 合并练习
    merge_exercises = stage_data.get("merge_exercises", [])
    # 检查合并练习的前置条件
    completed_lessons = {lid for lid, s in progress.items() if s == "completed"}
    available_merges = []
    for me in merge_exercises:
        triggers = set(me.get("trigger_after_lessons", []))
        if triggers.issubset(completed_lessons):
            available_merges.append(me)

    progress_all = get_progress()
    completed_cnt = sum(1 for v in progress_all.values() if v == "completed")
    total_cnt = sum(len(s["lessons"]) for s in stages)
    return render_template(
        "lesson.html",
        stages=stages,
        stage_data=stage_data,
        lesson=current_lesson,
        progress=progress,
        status=status,
        available_merges=available_merges,
        completed=completed_cnt,
        total=total_cnt,
        admin=session.get("admin", False),
    )

@app.route("/api/execute", methods=["POST"])
def api_execute():
    data = request.get_json()
    code = data.get("code", "")
    exercise_id = data.get("exercise_id", "")
    exercise_type = data.get("type", "lesson")  # "lesson" 或 "merge"

    if not code.strip():
        return jsonify({"passed": False, "error": "代码不能为空", "results": [], "output": ""})

    # 找到对应的练习
    exercise = None
    if exercise_type == "merge":
        exercise = find_merge_exercise(exercise_id)
    else:
        exercise = find_exercise(exercise_id)

    if not exercise:
        return jsonify({"passed": False, "error": "找不到该练习题", "results": [], "output": ""})

    # 执行并评判
    result = judge_exercise(code, exercise)
    save_attempt(exercise_id, code, result["passed"])

    # 如果通过且是课程练习（非合并），解锁下一课
    if result["passed"] and exercise_type == "lesson":
        lesson_id = "-".join(exercise_id.replace("ex-", "").split("-")[:2])  # ex-1-1-1 → 1-1
        unlock_next(lesson_id)

    return jsonify(result)

def find_exercise(exercise_id):
    """在所有 stage 中查找指定练习"""
    for i in range(1, 15):
        stage = load_stage(i)
        if not stage:
            continue
        for lesson in stage.get("lessons", []):
            for ex in lesson.get("exercises", []):
                if ex["id"] == exercise_id:
                    return ex
    return None

def find_merge_exercise(merge_id):
    """在所有 stage 中查找指定合并练习"""
    for i in range(1, 15):
        stage = load_stage(i)
        if not stage:
            continue
        for me in stage.get("merge_exercises", []):
            for ex in me.get("exercises", []):
                if ex["id"] == merge_id:
                    return ex
    return None

@app.route("/api/progress")
def api_progress():
    progress = get_progress()
    return jsonify(progress)

@app.route("/api/unlock-all", methods=["POST"])
def api_unlock_all():
    """解锁所有课程（需登录）"""
    if not session.get("admin"):
        return jsonify({"ok": False, "error": "请先登录"})
    conn = get_db()
    stages = load_all_stages()
    for stage in stages:
        for lesson in stage["lessons"]:
            conn.execute(
                "INSERT OR REPLACE INTO progress (lesson_id, status) VALUES (?, 'unlocked')",
                (lesson["id"],)
            )
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

@app.route("/api/set-progress", methods=["POST"])
def api_set_progress():
    """设置学习进度（需登录）"""
    if not session.get("admin"):
        return jsonify({"ok": False, "error": "请先登录"})
    data = request.get_json()
    completed = data.get("completed", [])
    unlocked = data.get("unlocked", [])
    conn = get_db()
    conn.execute("DELETE FROM progress")
    for lid in completed:
        conn.execute("INSERT OR REPLACE INTO progress (lesson_id, status) VALUES (?, 'completed')", (lid,))
    for lid in unlocked:
        conn.execute("INSERT OR REPLACE INTO progress (lesson_id, status) VALUES (?, 'unlocked')", (lid,))
    # 确保至少 1-1 是解锁的
    conn.execute("INSERT OR IGNORE INTO progress (lesson_id, status) VALUES (?, 'unlocked')", ("1-1",))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})

# ========== 登录 ==========

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        if username == "chan" and password == "070916":
            session["admin"] = True
            return redirect(url_for("index"))
        return render_template("login.html", error="用户名或密码错误")
    return render_template("login.html", error="")

@app.route("/logout")
def logout():
    session.pop("admin", None)
    return redirect(url_for("index"))

# ========== 启动 ==========

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("=" * 40)
    print("  Python 语法学习工具 已启动！")
    print(f"  请在浏览器中打开: http://127.0.0.1:{port}")
    print("=" * 40)
    app.run(host="0.0.0.0", port=port, debug=False)
