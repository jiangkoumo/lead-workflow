#!/usr/bin/env python3
"""按 diff 取可靠性清单里这次命中的条目，贴进审阅单。

用法：checklist.py --repo <仓库> --base <rev> --head <rev> --list <清单.json> [--max 10]

清单条目是项目层的（项目层 project.json 的 checklist 键）；gate.py pin 时从项目层固定提交读。
每条有 paths（改到的文件 glob）和 keywords（新增行正则），任一命中就触发；
同分按 weight 排，最多 --max 条（默认 10）。命中少于 3 条照实输出，不凑数。
只读，退出码总是 0。
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "--no-pager", *args], capture_output=True, text=True, check=True).stdout


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--list", required=True)
    ap.add_argument("--max", type=int, default=10)
    a = ap.parse_args()
    items = json.load(open(a.list, encoding="utf-8"))["items"]
    files = [f for f in git(a.repo, "diff", "--name-only", f"{a.base}...{a.head}").splitlines() if f]
    added = [l[1:] for l in git(a.repo, "diff", "--unified=0", f"{a.base}...{a.head}").splitlines()
             if l.startswith("+") and not l.startswith("+++")]
    hits = []
    for it in items:
        why = []
        pf = [f for f in files if any(fnmatch.fnmatch(f, g) or (g.startswith("**/") and fnmatch.fnmatch(f, g[3:]))
                                      for g in it["paths"])]
        if pf:
            why.append(f"路径 {pf[0]}" + (f" 等 {len(pf)} 个" if len(pf) > 1 else ""))
        for k in it["keywords"]:
            rx = re.compile(k)
            n = sum(1 for l in added if rx.search(l))
            if n:
                why.append(f"新增行含 /{k}/ ×{n}")
                break
        if why:
            hits.append((it["weight"], it, why))
    hits.sort(key=lambda h: -h[0])
    shown = hits[: a.max]
    print(f"本次 diff（{a.base[:9]}...{a.head[:9]}，{len(files)} 个文件）命中清单 {len(hits)} 条，列出 {len(shown)} 条：")
    for _, it, why in shown:
        print(f"- [{it['id']}] {it['text']}（触发：{'；'.join(why)}）")
    if not shown:
        print("- （无命中：只按任务意图审，不用对照清单）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
