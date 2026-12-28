#!/usr/bin/env python3
"""审阅报告末尾的 findings 块：解析与检查。用法：findings.py <REPORT.md> ...

报告最后放一个 ```findings 代码块，内容是一个 JSON 对象：
  {"findings": [...], "non_blocking": [...], "carried": [...]}
- findings：必须改，只收 阻断/高/中 三级。每条：id、tier、title、cmd、actual、expected、
  base（基点上同一命令的结果：通过 / 同样失败 / 未跑），可选 mechanical（文档/死代码/多余测试）、
  origin（返修轮才写：引入/加重/掩盖）、locations（同根因的多处位置）。
- non_blocking：低/建议/可选，最多 10 条，不拦交付，字段同上（cmd 可省）。
- carried：返修轮才有，上轮每条必须改一项：id（上轮的 id）、status（已关闭/未关闭/部分）、cmd、actual。
同一根因只算一条（一个 id，位置写进 locations）。没有问题就写空数组。
"""
import json
import re
import sys

GATE_TIERS = ("阻断", "高", "中")
NB_TIERS = ("低", "建议", "可选")
BASE = ("通过", "同样失败", "未跑")
MECH = ("文档", "死代码", "多余测试")
CARRIED = ("已关闭", "未关闭", "部分")
ORIGIN = ("引入", "加重", "掩盖")
BLOCK = re.compile(r"^```findings\s*\n(.*?)^```\s*$", re.M | re.S)


def parse(text):
    """返回 (数据, 问题列表)。没有块时数据为 None。"""
    m = BLOCK.findall(text)
    if not m:
        return None, ["报告末尾没有 ```findings 块"]
    if len(m) > 1:
        return None, [f"有 {len(m)} 个 findings 块，只能有一个"]
    try:
        d = json.loads(m[0])
    except json.JSONDecodeError as e:
        return None, [f"findings 块不是合法 JSON：{e}"]
    return d, check(d)


def check(d):
    bad = []
    if not isinstance(d, dict):
        return ["findings 块应是一个 JSON 对象"]
    ids = set()
    for key, tiers in (("findings", GATE_TIERS), ("non_blocking", NB_TIERS)):
        items = d.get(key, [])
        if not isinstance(items, list):
            bad.append(f"{key} 应是数组")
            continue
        for i, f in enumerate(items):
            fid = f.get("id") or f"{key}[{i}]"
            if fid in ids:
                bad.append(f"{fid}: id 重复（同根因只算一条）")
            ids.add(fid)
            if f.get("tier") not in tiers:
                bad.append(f"{fid}: {key} 的 tier 只能是 {'/'.join(tiers)}，实际 {f.get('tier')!r}")
            need = ("title", "cmd", "actual", "expected", "base") if key == "findings" else ("title",)
            for k in need:
                if not str(f.get(k, "")).strip():
                    bad.append(f"{fid}: 缺 {k}")
            if key == "findings" and f.get("base") not in BASE:
                bad.append(f"{fid}: base 只能是 {'/'.join(BASE)}")
            if f.get("mechanical") not in (None, *MECH):
                bad.append(f"{fid}: mechanical 只能是 {'/'.join(MECH)}")
            if f.get("origin") not in (None, *ORIGIN):
                bad.append(f"{fid}: origin 只能是 {'/'.join(ORIGIN)}")
        if key == "non_blocking" and isinstance(items, list) and len(items) > 10:
            bad.append(f"non_blocking 有 {len(items)} 条，最多 10 条（按影响留前 10，写明丢了几条）")
    for i, c in enumerate(d.get("carried", []) or []):
        if not c.get("id"):
            bad.append(f"carried[{i}]: 缺 id")
        if c.get("status") not in CARRIED:
            bad.append(f"carried[{i}]: status 只能是 {'/'.join(CARRIED)}")
    return bad


def is_regression(f):
    """基点上同一命令通过、被审提交上失败：改坏了基点已有的行为。"""
    return f.get("base") == "通过"


def main():
    rc = 0
    for p in sys.argv[1:]:
        d, bad = parse(open(p, encoding="utf-8").read())
        print(f"{'FAIL' if bad else 'PASS'} {p}")
        for b in bad:
            print(f"     {b}")
        if d and not bad:
            print(f"     必须改 {len(d.get('findings', []))} 条，非阻断 {len(d.get('non_blocking', []))} 条，"
                  f"上轮核对 {len(d.get('carried', []) or [])} 条")
        rc |= bool(bad)
    return rc


if __name__ == "__main__":
    sys.exit(main())
