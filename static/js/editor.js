/**
 * Python 学习工具 —— 代码编辑器 & 练习交互
 * 使用纯 textarea，零外部依赖
 */

let currentExerciseId = null;
let currentExerciseType = "lesson";
let completedExercises = new Set();

function getCode() {
    const ta = document.getElementById("codeEditor");
    return ta ? ta.value : "";
}

function setCode(text) {
    const ta = document.getElementById("codeEditor");
    if (ta) ta.value = text;
}

// ========== 全局函数 (供 HTML onclick 调用) ==========

function loadExercise(exerciseId, index) {
    const exercises = window.LESSON_DATA.exercises;
    const ex = exercises[index];
    if (!ex) return;

    currentExerciseId = exerciseId;
    currentExerciseType = "lesson";

    document.getElementById("exerciseSelector").style.display = "none";
    document.getElementById("exercisePanel").style.display = "block";
    document.getElementById("exerciseTitle").textContent = ex.title;
    document.getElementById("exerciseDesc").textContent = ex.description;

    const hintEl = document.getElementById("exerciseHint");
    if (ex.hint) {
        hintEl.style.display = "block";
        hintEl.textContent = "提示：" + ex.hint;
    } else {
        hintEl.style.display = "none";
    }

    // 重置结果和答案
    document.getElementById("outputPanel").style.display = "none";
    document.getElementById("resultBanner").style.display = "none";
    document.getElementById("resultBanner").className = "result-banner";
    document.getElementById("answerPanel").style.display = "none";
    document.getElementById("btnShowAnswer").style.display = "inline-block";
    document.getElementById("nextSection").style.display = "none";

    // 保存当前题目的答案
    currentExerciseAnswer = ex.answer || "";

    // 清空编辑器
    setCode("");
}

function switchToMergeExercise(mergeId, title) {
    currentExerciseId = mergeId;
    currentExerciseType = "merge";

    document.getElementById("exerciseSelector").style.display = "none";
    document.getElementById("exercisePanel").style.display = "block";
    document.getElementById("exerciseTitle").textContent = "🧩 " + title;

    // 从页面中找描述和答案
    var mergeCards = document.querySelectorAll(".merge-exercise");
    var desc = "";
    for (var i = 0; i < mergeCards.length; i++) {
        if (mergeCards[i].dataset.exerciseId === mergeId) {
            var pEls = mergeCards[i].querySelectorAll("p");
            if (pEls.length > 0) {
                desc = pEls[0].textContent;
            }
            currentExerciseAnswer = mergeCards[i].dataset.answer || "";
            break;
        }
    }
    document.getElementById("exerciseDesc").textContent = desc;
    document.getElementById("exerciseHint").style.display = "none";
    document.getElementById("outputPanel").style.display = "none";
    document.getElementById("resultBanner").style.display = "none";
    document.getElementById("resultBanner").className = "result-banner";
    document.getElementById("answerPanel").style.display = "none";
    document.getElementById("btnShowAnswer").style.display = "inline-block";
    document.getElementById("nextSection").style.display = "none";

    setCode("");
}

function backToSelector() {
    document.getElementById("exerciseSelector").style.display = "block";
    document.getElementById("exercisePanel").style.display = "none";
    currentExerciseId = null;
    checkAllDone();
}

function runCode() {
    var code = getCode();
    if (!code.trim()) return;

    var btnRun = document.getElementById("btnRun");
    btnRun.disabled = true;
    btnRun.textContent = "执行中...";

    fetch("/api/execute", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            code: code,
            exercise_id: currentExerciseId,
            type: currentExerciseType,
        }),
    })
    .then(function(resp) { return resp.json(); })
    .then(function(result) {
        // 显示输出
        var outputPanel = document.getElementById("outputPanel");
        var outputContent = document.getElementById("outputContent");
        outputPanel.style.display = "block";
        outputContent.textContent = result.overall_output || result.error || "(无输出)";

        // 显示结果
        var banner = document.getElementById("resultBanner");
        banner.style.display = "block";

        if (result.passed) {
            banner.className = "result-banner success";
            banner.innerHTML = "✅ 正确！全部测试用例通过。";
            if (currentExerciseType === "lesson") {
                completedExercises.add(currentExerciseId);
            }
        } else {
            banner.className = "result-banner fail";
            var msg = "❌ 未通过。";
            if (result.error) {
                msg += "<br>错误信息：" + result.error;
            } else if (result.results) {
                for (var i = 0; i < result.results.length; i++) {
                    var r = result.results[i];
                    if (!r.passed) {
                        msg += "<br>测试用例 " + r.case + "：你的输出 <code>" + escapeHtml(r.output) + "</code>，期待 <code>" + escapeHtml(r.expected) + "</code>";
                    }
                }
            }
            banner.innerHTML = msg;
        }

        checkAllDone();
    })
    .catch(function(err) {
        var banner = document.getElementById("resultBanner");
        banner.style.display = "block";
        banner.className = "result-banner fail";
        banner.textContent = "请求失败：" + err.message;
    })
    .finally(function() {
        btnRun.disabled = false;
        btnRun.textContent = "▶ 运行代码";
    });
}

function checkAllDone() {
    var exercises = window.LESSON_DATA.exercises;
    var allDone = exercises.every(function(ex) { return completedExercises.has(ex.id); });
    if (allDone) {
        document.getElementById("nextSection").style.display = "block";
    }
}

function escapeHtml(text) {
    if (!text) return "";
    var div = document.createElement("div");
    div.textContent = text;
    return div.innerHTML;
}

// ========== 查看答案 ==========

var currentExerciseAnswer = "";

function showAnswer() {
    document.getElementById("answerPanel").style.display = "block";
    document.getElementById("answerContent").textContent = currentExerciseAnswer;
    document.getElementById("btnShowAnswer").style.display = "none";
}

function hideAnswer() {
    document.getElementById("answerPanel").style.display = "none";
    document.getElementById("btnShowAnswer").style.display = "inline-block";
}

// ========== 键盘快捷键 ==========
document.addEventListener("keydown", function(e) {
    if ((e.ctrlKey || e.metaKey) && e.key === "Enter") {
        e.preventDefault();
        runCode();
    }
    // Tab 键支持：插入 4 个空格
    if (e.key === "Tab" && document.activeElement && document.activeElement.id === "codeEditor") {
        e.preventDefault();
        var ta = document.getElementById("codeEditor");
        var start = ta.selectionStart;
        var end = ta.selectionEnd;
        ta.value = ta.value.substring(0, start) + "    " + ta.value.substring(end);
        ta.selectionStart = ta.selectionEnd = start + 4;
    }
});
