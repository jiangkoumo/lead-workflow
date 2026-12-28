#!/usr/bin/env python3
"""派单前检查任务单。用法：task_lint.py [--project <项目层>] [--kind task|review|verify] <任务单.md> ...

单子类型默认按文件名判断：含 REVIEW → review，含 VERIFY → verify；文件名看不出（如 pin 生成的 SHEET.md）
再看标题行：含「完整审阅」或「复审」→ review，含「验证」→ verify；其余 task。
通用规则写在这里；项目层 project.json 的 task_lint_extra 可按类型追加「必须出现的词」。
档位：通用层 gates.default.json，项目层 gates 键覆盖。新规则先 observe（只报不拦）。任一硬规则不过退出码 1。

返修轮（文件名含 FIX<n>/R<n>/返修，或标题行写「返修」）：
- review_fix_round_verify：返修轮的审阅单应用 VERIFY 模板；用 REVIEW 全审要在单里写「全审理由：……」（只限新行为或重设计）。
- fix_round_limit：返修最多两轮，第 3 轮返修单不派（单里有「用户原话：……」才放行），改为重拆、换更强模型重写或列已知限制。
其他：
- task_lint_banned_words：审阅/验证单不许出现易被安全过滤误判的词（BANNED，代码块里的不算）；写手单另一档 task_lint_banned_words_task。
- task_lint_design_owner：任务单提到线程/锁/超时，就要有「设计」一节写清哪个线程拥有哪些状态。
- task_lint_scope_out：任务单「范围外」逐类写：既有问题、加固、共享契约、相邻功能。
- task_lint_size：任务单写「规模：小」或「规模：大」。
- task_lint_findings_block：审阅/验证单要求报告带严重度分级和 findings 块。
- inflight_conflict：给了 --inflight-repo 时，拿任务单「计划改动路径」和在跑 worktree 比对（inflight.py）。
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import inflight  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
SECTION_DONE = re.compile(r"^##\s*完成条件\s*$(.*?)(?=^##\s|\Z)", re.M | re.S)

COMMON = [
    ("有「完成条件」一节，且里面至少有一条用反引号写的命令或路径",
     lambda t: bool(SECTION_DONE.search(t)) and "`" in SECTION_DONE.search(t).group(1)),
    ("结尾要求「写完再结束」", lambda t: "写完再结束" in t),
    ("不写行数预算", lambda t: not re.search(r"几百行|行以内|不超过\s*\d+\s*行|行数预算|目标在.{0,8}行", t)),
]
TASK = [
    ("要求开工前用自己的话复述", lambda t: "复述" in t),
]
REVIEW = [
    ("不写「只读、不跑测试」（审阅者要在自己副本跑复现）",
     lambda t: not re.search(r"不跑测试|只读审阅|（只读）|\(只读\)", t)),
    ("写明在自己的副本里工作、不碰被审分支", lambda t: "自己的副本" in t and "不碰被审分支" in t),
    ("必须改要带命令、实际输出、应有输出", lambda t: "实际" in t and "应有输出" in t),
    ("允许「无必须改」", lambda t: "无必须改" in t),
    ("报告列出丢弃项", lambda t: "丢弃" in t),
]
VERIFY = REVIEW + [
    ("重跑上轮必须改的复现命令", lambda t: "上轮" in t and "重跑" in t),
    ("只看返修 diff，不重新通审", lambda t: "不重新通审" in t),
]
SIX = ["变更理由", "做了什么", "变更范围", "取舍", "影响范围", "验证结果与复验方法"]
OBSERVE = {
    "task": [("task_lint_six_sections", "交付要求按六节写报告（变更理由…验证结果与复验方法）",
              lambda t: all(x in t for x in SIX))],
    "review": [("task_lint_review_pinned_sha", "写明固定的被审提交（完整哈希或模板占位）并要求先跑 check",
                lambda t: "被审提交" in t and " check --dir" in t
                and bool(re.search(r"`[0-9a-f]{40}`|<完整提交哈希>", t)))],
}
OBSERVE["verify"] = OBSERVE["review"]

BANNED = re.compile(r"打破|对抗|攻击|注入|劫持|黑客|渗透|interrogat\w*|exploit\w*|payload\w*|attack\w*|adversar\w*"
                    r"|hack\w*|\bbreak(?:s|ing)?\b", re.I)
FENCE = re.compile(r"^```.*?^```\s*$", re.M | re.S)
CONCURRENCY = re.compile(r"线程|锁|超时|thread|mutex|rwlock|condvar|timeout|spawn|channel|recv_timeout", re.I)


def section(t, name):
    m = re.search(rf"^##\s*{name}[^\n]*$(.*?)(?=^##\s|\Z)", t, re.M | re.S)
    return m.group(1) if m else None


def filled(body):
    """去掉 <占位> 后还剩实际内容。"""
    return bool(body) and bool(re.sub(r"<[^<>\n]*>|[\s：:\-（）()]", "", body))


def banned_hits(t):
    return sorted({m.group(0) for m in BANNED.finditer(FENCE.sub("", t))})


def task_checks(t, kind):
    # 审阅/验证单会发给 OpenAI 模型，最容易被拦，单独一档；写手单里 payload 之类常是正常术语，另一档
    hits = banned_hits(t)
    key = "task_lint_banned_words_task" if kind == "task" else "task_lint_banned_words"
    return [(key, f"不用易被安全过滤误判的词（用核对式说法）：{' '.join(hits)}", not hits)]


def task_only_checks(t):
    out = []
    out.append(("task_lint_size", "写「规模：小」或「规模：大」", bool(re.search(r"规模[:：]\s*[小大]", t))))
    so = section(t, "范围外")
    cats = ["既有问题", "加固", "共享契约", "相邻功能"]
    ok = so is not None and all(re.search(rf"{c}[^\n]*[：:]\s*(?!<)\S", so) for c in cats)
    out.append(("task_lint_scope_out", "「范围外」逐类写清：既有问题、加固（契约外新保证）、共享契约与文档、相邻功能", ok))
    body = re.sub(r"<[^<>\n]*>", "", t)
    if CONCURRENCY.search(FENCE.sub("", body)):
        d = section(t, "设计")
        ok = filled(d) and "拥有" in re.sub(r"<[^<>\n]*>", "", d)
        out.append(("task_lint_design_owner", "涉及线程/锁/超时：「设计」一节写清哪个线程拥有哪些状态、锁和超时归谁", ok))
    return out


def review_checks(t):
    ok = "findings" in t and "阻断" in t and "非阻断" in t
    return [("task_lint_findings_block", "审阅/验证单要求按严重度分级、报告末尾带 findings 块（模板「分级」一节）", ok)]


FIX_NAME = re.compile(r"(?:FIX|(?<![A-Z])R)(\d+)(?![0-9])|返修(?:第)?\s*(\d+)?")


def fix_round(path, text):
    """返修轮次：0 表示不是返修。文件名优先，其次标题行。"""
    title = text.lstrip().split("\n", 1)[0]
    for src in (os.path.basename(path).upper(), title):
        m = FIX_NAME.search(src)
        if m:
            n = m.group(1) or m.group(2)
            return int(n) if n else 1
    return 0


def round_rules(path, kind, text):
    out = []
    n = fix_round(path, text)
    if kind == "task" and "截图" in text:
        out.append(("ui_shots_last",
                    "界面单要写明：中途不截图，提交且测试通过后最后一步一次性出改前改后对比图，贴线程最后一条回复",
                    bool(re.search(r"中途不.{0,4}截|过程中.{0,6}不截", text)) and "最后一条回复" in text))
    if not n:
        return out
    if kind == "review" and n >= 1:
        ok = bool(re.search(r"全审理由[:：]\s*\S{4,}", text))
        out.append(("review_fix_round_verify",
                    f"返修第 {n} 轮的审阅应用 VERIFY 模板（只重跑上轮必须改的复现、看返修 diff）；"
                    "确属新行为或重设计才用 REVIEW，并写「全审理由：……」", ok))
    if kind == "task":
        out.append(("fix_round_restate",
                    "返修单要写开工前逐条复述每条必须改：根因猜测、怎么验证、不碰什么",
                    "复述" in text and "根因" in text and bool(re.search(r"不碰|范围外", text))))
    if kind == "task" and n >= 3 and not re.search(r"用户原话[:：]\s*\S{2,}", text):
        out.append(("fix_round_limit",
                    f"这是第 {n} 轮返修，返修最多两轮：改为重拆、换更强模型重写或列已知限制", False))
    return out


def load_gates(project):
    g = json.load(open(os.path.join(HERE, "..", "gates.default.json"), encoding="utf-8"))
    cfg = {}
    if project:
        cfg = json.load(open(os.path.join(project, "project.json"), encoding="utf-8"))
        g.update(cfg.get("gates", {}))
    return g, cfg


def lint(path, kind, gates, cfg, inflight_repo=None, inflight_base=None, inflight_self=None):
    t = re.sub(r"<!--.*?-->", "", open(path, encoding="utf-8").read(), flags=re.S)
    rules = COMMON + {"task": TASK, "review": REVIEW, "verify": VERIFY}.get(kind, [])
    extra = cfg.get("task_lint_extra", {})
    for k in [kind] + (["review"] if kind == "verify" else []):
        for name, word in extra.get(k, []):
            rules.append((name, lambda t, w=word: w in t))
    bad = [name for name, ok in rules if not ok(t)]
    notes = []
    for key, name, ok in OBSERVE.get(kind, []):
        if not ok(t):
            (bad if gates.get(key, "observe") == "enforce" else notes).append(name)
    extra_rules = round_rules(path, kind, t) + task_checks(t, kind) + \
        (task_only_checks(t) if kind == "task" else review_checks(t))
    for key, name, ok in extra_rules:
        if not ok:
            (bad if gates.get(key, "observe") == "enforce" else notes).append(name)
    if kind == "task" and inflight_repo:
        paths = re.findall(r"`([^`\s]+)`", section(t, "计划改动路径") or "")
        if not paths:
            notes.append("没写「计划改动路径」，没法比对在跑 worktree")
        else:
            found = inflight.check(inflight_repo, inflight_base, paths, inflight_self, cfg.get("hotspots", []))
            for wt, br, hit in found:
                msg = f"和在跑的 {wt}（{br}）改动重叠：{' '.join(hit[:5])}"
                (bad if gates.get("inflight_conflict", "observe") == "enforce" else notes).append(msg)
    return bad, notes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project")
    ap.add_argument("--kind", choices=["task", "review", "verify"])
    ap.add_argument("--inflight-repo", help="给了就拿「计划改动路径」和这个仓库在跑的 worktree 比对")
    ap.add_argument("--inflight-base", default="HEAD", help="主线分支或提交（默认仓库 HEAD）")
    ap.add_argument("--self", help="本单自己的 worktree（比对时跳过）")
    ap.add_argument("files", nargs="+")
    a = ap.parse_args()
    gates, cfg = load_gates(a.project)
    failed = False
    for f in a.files:
        name = os.path.basename(f).upper()
        kind = a.kind or ("verify" if "VERIFY" in name else "review" if "REVIEW" in name else None)
        if not kind:
            title = open(f, encoding="utf-8").read().lstrip().split("\n", 1)[0]
            # 只认 pin 生成的标题，免得写手单标题里带「验证」被误判
            kind = ("review" if "完整审阅（复现核对）" in title or re.search(r"返修.*复审", title)
                    else "verify" if re.search(r"第\s*\d+\s*轮验证", title) else "task")
        bad, notes = lint(f, kind, gates, cfg, a.inflight_repo, a.inflight_base, a.self)
        print(f"{'FAIL' if bad else 'PASS'} {f} ({kind})")
        for b in bad:
            print(f"     缺：{b}")
        for n in notes:
            print(f"     观察（不拦）：缺 {n}")
        failed |= bool(bad)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
