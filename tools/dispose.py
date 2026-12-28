#!/usr/bin/env python3
"""审阅意见的处置记录（派单方用）。状态记在卡目录 rounds.json，按闸门目录的 PIN.json 找卡。

  dispose.py ingest --dir <闸门目录> --report <审阅报告>
      读报告末尾的 findings 块：新的必须改登记为「待处置」；返修轮的 carried 逐条更新上轮条目
      （已关闭→已关闭；未关闭/部分→open_rounds 加一）。非阻断只记数，不进处置。
  dispose.py set --dir <闸门目录> --id <id> --verdict 确认|驳回|无法核实 [--basis "<依据>"]
                 [--scope 基点已有|范围外|契约外新保证|同根因:<id>]
      派单方重跑后只用这三种结论。驳回必须写依据：事实依据要带反引号命令及其输出；范围依据用 --scope。
      改坏基点已有行为的（findings 里 base=通过）是回归，不能按范围驳回。无法核实交用户定。
  dispose.py close --dir <闸门目录> --id <id> --mechanical "<核对说明>"
      注释/文档/死代码/多余测试这类机械问题：派单方核对返修后直接关，不开审阅轮。
  dispose.py list --dir <闸门目录>
"""
import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card as C  # noqa: E402
import findings as F  # noqa: E402

SCOPES = ("基点已有", "范围外", "契约外新保证")


def ctx(d):
    pin = json.load(open(os.path.join(d, "PIN.json"), encoding="utf-8"))
    if not pin.get("card_dir"):
        raise SystemExit("这个闸门目录 pin 时没给 --card，没有卡状态可记。")
    return pin, pin["card_dir"], C.load(pin["card_dir"])


def round_entry(st, n):
    """按轮号取卡里那一次 pin 的记录（不是最近一次）。"""
    for r in st["rounds"]:
        if r.get("n") == n:
            return r
    raise SystemExit(f"卡里没有第 {n} 轮的 pin 记录：先 gate.py pin --card")


def cmd_ingest(a):
    pin, cdir, st = ctx(a.dir)
    d, bad = F.parse(open(a.report, encoding="utf-8").read())
    if bad:
        print("findings 块有问题，没登记：\n     " + "\n     ".join(bad))
        return 1
    rnd = pin.get("round", 0)
    for c in d.get("carried", []) or []:
        f = st["findings"].get(c["id"])
        if not f:
            print(f"注意：carried {c['id']} 在卡状态里没有，跳过")
            continue
        f.setdefault("history", []).append({"round": rnd, "status": c["status"], "at": C.now()})
        if c["status"] == "已关闭":
            f["status"] = "已关闭"
        elif f["status"] in C.OPEN:
            f["open_rounds"] = f.get("open_rounds", 0) + 1
    for f in d.get("findings", []):
        fid = f"R{rnd}-{f['id']}"
        if fid in st["findings"]:
            continue
        st["findings"][fid] = {k: f.get(k) for k in ("tier", "title", "cmd", "actual", "expected", "base",
                                                      "mechanical", "origin", "locations")}
        st["findings"][fid].update(round=rnd, status="待处置", open_rounds=0, report=os.path.abspath(a.report))
    r = round_entry(st, rnd)
    r.setdefault("reports", []).append(os.path.abspath(a.report))
    r["non_blocking"] = len(d.get("non_blocking", []))
    C.save(cdir, st)
    print(f"登记：必须改 {len(d.get('findings', []))} 条（id 前缀 R{rnd}-），上轮核对 {len(d.get('carried', []) or [])} 条，"
          f"非阻断 {len(d.get('non_blocking', []))} 条（不进处置）")
    return cmd_list(a)


def cmd_set(a):
    pin, cdir, st = ctx(a.dir)
    f = st["findings"].get(a.id)
    if not f:
        raise SystemExit(f"没有 {a.id}；先 ingest，id 带轮次前缀（如 R0-F1）")
    if a.verdict == "驳回":
        if a.scope:
            if F.is_regression(f):
                raise SystemExit(f"{a.id} 在基点上通过、被审提交上失败，是回归，不能按范围驳回；只能用事实依据驳回。")
            if not (a.scope in SCOPES or re.fullmatch(r"同根因:\S+", a.scope)):
                raise SystemExit(f"--scope 只能是 {'/'.join(SCOPES)} 或 同根因:<id>")
        elif not (a.basis and "`" in a.basis):
            raise SystemExit("事实依据驳回要写重跑的命令（反引号）和它的输出；"
                             "「实现是对的」「测试过了」「不太可能」本身不算依据。")
    if a.verdict == "无法核实" and not a.basis:
        raise SystemExit("无法核实要写双方各自的证据和卡在哪，交用户定。")
    f["status"] = a.verdict
    f["disposition"] = {"verdict": a.verdict, "basis": a.basis, "scope": a.scope, "round": pin.get("round", 0), "at": C.now()}
    C.save(cdir, st)
    print(f"{a.id}：{a.verdict}" + (f"（范围：{a.scope}）" if a.scope else ""))
    return 0


def cmd_close(a):
    pin, cdir, st = ctx(a.dir)
    f = st["findings"].get(a.id)
    if not f:
        raise SystemExit(f"没有 {a.id}")
    if not f.get("mechanical"):
        raise SystemExit(f"{a.id} 没标 mechanical（文档/死代码/多余测试），逻辑问题要走验证轮。")
    f["status"] = "已关闭"
    f["disposition"] = {"verdict": "确认", "closed_by": "派单方核对", "basis": a.mechanical, "at": C.now()}
    C.save(cdir, st)
    print(f"{a.id}：机械问题，派单方核对后关闭")
    return 0


def cmd_list(a):
    _, _, st = ctx(a.dir)
    print(f"卡 {st['card']}：{len(st['rounds'])} 次 pin（最近一轮 n={st['rounds'][-1]['n'] if st['rounds'] else '-'}）")
    for k, f in st["findings"].items():
        extra = f"，已过 {f.get('open_rounds', 0)} 轮返修未关" if f["status"] in C.OPEN and f.get("open_rounds") else ""
        print(f"  {k} [{f.get('tier')}] {f['status']}{extra} {f.get('title', '')[:60]}")
    return 0


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ingest"); p.add_argument("--dir", required=True); p.add_argument("--report", required=True)
    p = sub.add_parser("set"); p.add_argument("--dir", required=True); p.add_argument("--id", required=True)
    p.add_argument("--verdict", required=True, choices=["确认", "驳回", "无法核实"])
    p.add_argument("--basis"); p.add_argument("--scope")
    p = sub.add_parser("close"); p.add_argument("--dir", required=True); p.add_argument("--id", required=True)
    p.add_argument("--mechanical", required=True)
    sub.add_parser("list").add_argument("--dir", required=True)
    a = ap.parse_args()
    a.dir = os.path.abspath(a.dir)
    return {"ingest": cmd_ingest, "set": cmd_set, "close": cmd_close, "list": cmd_list}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
