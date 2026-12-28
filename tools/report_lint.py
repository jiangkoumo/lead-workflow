#!/usr/bin/env python3
"""检查写手交卷报告是否按六段写。用法：report_lint.py [--enforce] [--gates <合并后的档位.json>] <REPORT.md> ...

六段（照 pstack PR 正文写法）：变更理由、做了什么、变更范围、取舍、影响范围、验证结果与复验方法。
第六段必须写清怎么验证的：至少一条反引号命令，或明写「未验证」。
档位看 --gates 文件（gate.py 传入通用层默认档位合并项目层覆盖后的结果；不给就读 ../gates.default.json）的 report_six_sections：observe 只报不拦（退出码 0），enforce 不过退出码 1；--enforce 强制拦。
"""
import json
import os
import re
import sys

SECTIONS = ["变更理由", "做了什么", "变更范围", "取舍", "影响范围", "验证结果与复验方法"]


def section(text, name):
    m = re.search(rf"^#+\s*(?:\d+[.、)]\s*)?{name}[^\n]*$(.*?)(?=^#+\s|\Z)", text, re.M | re.S)
    return m.group(1) if m else None


def lint(path):
    t = open(path, encoding="utf-8").read()
    bad = []
    first = t.lstrip().splitlines()[0].strip() if t.strip() else ""
    if first not in ("完成", "部分完成", "阻塞"):
        bad.append(f"第一行应只写 完成/部分完成/阻塞，实际「{first[:30]}」")
    for s in SECTIONS:
        body = section(t, s)
        if body is None:
            bad.append(f"缺「{s}」一节")
        elif not body.strip():
            bad.append(f"「{s}」一节是空的")
    v = section(t, SECTIONS[-1])
    if v is not None and v.strip() and "`" not in v and "未验证" not in v:
        bad.append("「验证结果与复验方法」没有可重跑的命令，也没写「未验证」")
    if not t.rstrip().endswith("DONE"):
        bad.append("最后一行不是 DONE")
    return bad


def main():
    args = sys.argv[1:]
    enforce = "--enforce" in args
    here = os.path.dirname(os.path.abspath(__file__))
    gates = os.path.join(here, "..", "gates.default.json")
    if "--gates" in args:
        i = args.index("--gates")
        gates = args[i + 1]
        del args[i:i + 2]
    files = [a for a in args if a != "--enforce"]
    try:
        mode = json.load(open(gates))["report_six_sections"]
    except Exception:
        mode = "observe"
    enforce = enforce or mode == "enforce"
    failed = False
    for f in files:
        bad = lint(f)
        tag = "PASS" if not bad else ("FAIL" if enforce else "观察")
        print(f"{tag} {f}")
        for b in bad:
            print(f"     {b}")
        failed |= bool(bad)
    return 1 if (failed and enforce) else 0


if __name__ == "__main__":
    sys.exit(main())
