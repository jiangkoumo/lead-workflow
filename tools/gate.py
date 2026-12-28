#!/usr/bin/env python3
"""复审与收单闸门（通用层）：固定被审提交、先跑便宜检查、检查一律取基线版本。

用法（--project 指向项目层目录，里面有 project.json）：
  gate.py --project <项目层> pin    --repo <仓库> --ref <分支> --base <基点> --dir <闸门目录>
                                    [--cheap '<命令>' ...] [--rules-arg <参数> ...]
      记下分支当前头（被审提交）、通用层与项目层各自的已提交版本；在被审提交的临时副本里跑
      项目规则（project.json 的 rules_cmd）和便宜检查（default_cheap 加 --cheap）。任一失败：
      打回，不进复审（退出码 1）。都过：写 PIN.json 与 CHECKLIST.md（项目清单里本次 diff 命中的条目）。
      带 --card <单号> 时按卡记轮次（卡目录见 card.py）：
        --round <n>（默认按已 pin 的次数）：0 是首轮审阅，k 是第 k 轮返修后的复审。
        --contract <任务单>：首轮冻结成 CONTRACT.md；之后任务单变了要 --contract-change "<用户原话>"。
        --size 小|大：首轮记下卡的规模（小卡首轮也只派单人验证）。
        第 1 轮起只生成 VERIFY 单（只核对上轮必须改是否关闭、看返修 diff）；确属新行为或重设计用
        --full-reason "<理由>" 才生成 REVIEW 单。第 3 轮起、或有条目确认后两轮返修仍未关，须 --user-ok "<用户原话>"。
        生成的审阅单在 <闸门目录>/SHEET.md，报告写 <闸门目录>/REPORT.md。
  gate.py --project <项目层> check  --dir <闸门目录>   分支头变了：写 VOID.json，作废（退出码 2）。
  gate.py --project <项目层> rules  --dir <闸门目录>   用固定版本的规则判被审提交（审阅者贴报告用）。
  gate.py --project <项目层> accept --dir <闸门目录> [--report <写手报告>]   收单：先 check，再判规则与六段报告。

为什么这样：任务分支、任务 worktree、规则目录的工作区都可能被任务改。闸门只认通用层与项目层
在 pin 那一刻已提交的版本（git 对象不可改），工作区未提交改动不算数；闸门脚本本身有未提交改动就拒绝运行。
项目自己的检查脚本若在产品仓库里，由项目规则命令负责只取 --base 那一版（见各项目层说明）。
"""
import argparse
import datetime
import re
import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import card as C  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
GENERIC = os.path.dirname(HERE)


def git(repo, *args, check=True):
    r = subprocess.run(["git", "-C", repo, "--no-pager", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} 失败: {r.stderr.strip()}")
    return r.stdout.strip()


def self_check():
    dirty = git(GENERIC, "status", "--porcelain", "--", "tools/gate.py")
    if dirty:
        raise SystemExit("闸门脚本 tools/gate.py 有未提交改动，拒绝运行。先提交或还原。")


def snapshot(repo, sha, dest):
    os.makedirs(dest, exist_ok=True)
    p = subprocess.Popen(["git", "-C", repo, "archive", sha], stdout=subprocess.PIPE)
    subprocess.run(["tar", "-x", "-C", dest], stdin=p.stdout, check=True)
    if p.wait() != 0:
        raise SystemExit(f"导出 {repo}@{sha} 失败")


class Snap:
    """通用层与项目层在固定提交上的只读副本。"""

    def __init__(self, gen_sha, proj, proj_sha):
        self.tmp = tempfile.mkdtemp(prefix="gate-")
        self.gen = os.path.join(self.tmp, "generic")
        self.proj = os.path.join(self.tmp, "project")
        snapshot(GENERIC, gen_sha, self.gen)
        snapshot(proj, proj_sha, self.proj)
        self.cfg = json.load(open(os.path.join(self.proj, "project.json"), encoding="utf-8"))
        self.gates = json.load(open(os.path.join(self.gen, "gates.default.json"), encoding="utf-8"))
        self.gates.update(self.cfg.get("gates", {}))
        self.gates_file = os.path.join(self.tmp, "gates.merged.json")
        json.dump(self.gates, open(self.gates_file, "w"))

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def rules(self, pin, out=None):
        cmd = self.cfg.get("rules_cmd")
        if not cmd:
            return 0, "SKIP rules（项目层没配 rules_cmd）\n"
        subst = {"project": self.proj, "generic": self.gen, "repo": pin["repo"], "base": pin["base"], "head": pin["head"]}
        argv = [c.format(**subst) for c in cmd] + pin.get("rules_args", [])
        r = subprocess.run(argv, capture_output=True, text=True)
        text = r.stdout + r.stderr
        if out:
            open(out, "w").write(text)
        return r.returncode, text


def load_pin(d):
    p = os.path.join(d, "PIN.json")
    if not os.path.exists(p):
        raise SystemExit(f"{p} 不存在：先 pin")
    return json.load(open(p, encoding="utf-8"))


def cmd_pin(a):
    os.makedirs(a.dir, exist_ok=True)
    repo = os.path.abspath(a.repo)
    pin = {"repo": repo, "ref": a.ref,
           "head": git(repo, "rev-parse", f"{a.ref}^{{commit}}"),
           "base": git(repo, "rev-parse", f"{a.base}^{{commit}}"),
           "generic_sha": git(GENERIC, "rev-parse", "HEAD"),
           "project": a.project, "project_sha": git(a.project, "rev-parse", "HEAD"),
           "pinned_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
           "rules_args": a.rules_arg, "cheap": [], "status": "pinning"}
    print(f"被审提交 {pin['head']}（{a.ref}），基点 {pin['base'][:9]}，"
          f"通用层@{pin['generic_sha'][:9]}，项目层@{pin['project_sha'][:9]}")
    if a.card:
        ok = card_pre(a, pin)
        if not ok:
            pin["status"] = "rejected"
            json.dump(pin, open(os.path.join(a.dir, "PIN.json"), "w"), ensure_ascii=False, indent=1)
            return 1
    for name, path in (("通用层", GENERIC), ("项目层", a.project)):
        dirty = git(path, "status", "--porcelain")
        if dirty:
            print(f"注意：{name}有未提交改动，不算数，只用已提交版本：\n     " + dirty.replace("\n", "\n     "))
    with Snap(pin["generic_sha"], a.project, pin["project_sha"]) as s:
        rc, text = s.rules(pin, os.path.join(a.dir, "pin-rules.log"))
        print(text.rstrip())
        pin["rules_rc"] = rc
        failed = rc != 0 and s.gates.get("rules", "enforce") == "enforce"
        cl = s.cfg.get("checklist")
        if cl:
            r = subprocess.run([sys.executable, "-B", os.path.join(s.gen, "tools", "checklist.py"), "--repo", repo,
                                "--base", pin["base"], "--head", pin["head"], "--list", os.path.join(s.proj, cl)],
                               capture_output=True, text=True)
            open(os.path.join(a.dir, "CHECKLIST.md"), "w").write(r.stdout + r.stderr)
        cheap = s.cfg.get("default_cheap", []) + a.cheap
        if cheap:
            src = os.path.join(a.dir, "src")
            git(repo, "worktree", "remove", "--force", src, check=False)
            shutil.rmtree(src, ignore_errors=True)
            git(repo, "worktree", "add", "--detach", src, pin["head"])
            try:
                for i, c in enumerate(cheap, 1):
                    c = c.format(base=pin["base"], head=pin["head"])
                    log = os.path.join(a.dir, f"cheap-{i}.log")
                    with open(log, "w") as fh:
                        crc = subprocess.run(["bash", "-c", c], cwd=src, stdout=fh, stderr=subprocess.STDOUT).returncode
                    pin["cheap"].append({"cmd": c, "rc": crc, "log": log})
                    print(f"{'PASS' if crc == 0 else 'FAIL'} 便宜检查 {i}: {c}（rc={crc}，日志 {log}）")
                    failed |= crc != 0 and s.gates.get("cheap_checks_before_review", "enforce") == "enforce"
            finally:
                git(repo, "worktree", "remove", "--force", src, check=False)
    pin["status"] = "rejected" if failed else "pinned"
    json.dump(pin, open(os.path.join(a.dir, "PIN.json"), "w"), ensure_ascii=False, indent=1)
    if failed:
        print("打回：便宜检查没过，不进复审。修好后重新 pin。")
        return 1
    print(f"已固定。审阅单写被审提交 {pin['head']}，清单见 {os.path.join(a.dir, 'CHECKLIST.md')}")
    if a.card:
        card_post(a, pin)
    return 0


def card_pre(a, pin):
    """按卡定轮次、冻结契约、熔断。返回 False 表示拒绝 pin。"""
    with Snap(pin["generic_sha"], a.project, pin["project_sha"]) as s:
        cfg, gates = s.cfg, s.gates
    cdir = C.card_dir(cfg, a.project, a.card)
    st = C.load(cdir, a.card)
    rnd = a.round if a.round is not None else len(st["rounds"])
    refuse = []

    def judge(key, msg):
        mode = gates.get(key, "observe")
        (refuse.append(msg) if mode == "enforce" else print(f"观察（不拦）[{key}]：{msg}"))

    # 冻结契约
    cpath = os.path.join(cdir, "CONTRACT.md")
    if a.contract:
        new = C.sha256(a.contract)
        if st["contract_sha256"] is None:
            os.makedirs(cdir, exist_ok=True)
            shutil.copyfile(a.contract, cpath)
            st["contract_sha256"] = new
            print(f"契约已冻结：{cpath}")
        elif new != st["contract_sha256"]:
            if a.contract_change:
                shutil.copyfile(cpath, cpath + f".r{rnd}.bak")
                shutil.copyfile(a.contract, cpath)
                st["contract_sha256"] = new
                st["user_ok"].append({"round": rnd, "what": "改契约", "words": a.contract_change, "at": C.now()})
                print("契约按用户原话更新，旧版留 .bak")
            else:
                judge("contract_frozen", "任务单和冻结的 CONTRACT.md 不一样；改契约要 --contract-change \"<用户原话>\"")
    elif st["contract_sha256"] is None:
        judge("contract_frozen", "首轮没给 --contract，契约没冻结")
    if a.size:
        st["size"] = a.size
    pend = [k for k, f in st["findings"].items() if f["status"] == "待处置"]
    if rnd >= 1 and pend:
        judge("dispositions_complete", "上轮意见还没处置完：" + " ".join(pend) + "（dispose.py set/close）")
    # 轮数熔断
    stuck = C.stuck(st)
    if rnd >= 3 or stuck:
        why = []
        if rnd >= 3:
            why.append(f"这是第 {rnd} 轮返修后的复审，返修最多两轮")
        for k, f in stuck.items():
            why.append(f"{k}「{(f.get('title') or '')[:40]}」确认后已过 {f['open_rounds']} 轮返修仍未关")
        if a.user_ok:
            st["user_ok"].append({"round": rnd, "what": "继续返修", "words": a.user_ok, "at": C.now()})
            print("熔断已由用户原话放行：" + "；".join(why))
        else:
            judge("fix_round_limit", "；".join(why) + "。停下报用户，给编号选项："
                  "1 接受现状、记为未解决（已知限制）；2 改契约或重拆；3 再返修一轮（要用户原话 --user-ok）")
    if refuse:
        print("拒绝 pin：\n     " + "\n     ".join(refuse))
        return False
    kind = "review" if (rnd == 0 and st.get("size") != "小") or a.full_reason else "verify"
    if rnd >= 1 and a.full_reason:
        print(f"返修轮按全审派，理由：{a.full_reason}")
    pin.update(card=a.card, card_dir=cdir, round=rnd, review_kind=kind, full_reason=a.full_reason)
    st["_pending"] = {"n": rnd, "kind": kind}
    C.save(cdir, st)
    return True


def fill(text, cfg, values):
    for k, v in cfg.items():
        if isinstance(v, list):
            v = " ".join(v)
        if isinstance(v, str):
            text = text.replace(f"<项目层:{k}>", v)
    for k, v in values.items():
        text = text.replace(f"<{k}>", v)
    return text


def card_post(a, pin):
    """记一轮，生成审阅单 SHEET.md。"""
    cdir = pin["card_dir"]
    st = C.load(cdir)
    st.pop("_pending", None)
    prev = st["rounds"][-1]["head"] if st["rounds"] else pin["base"]
    st["rounds"].append({"n": pin["round"], "dir": a.dir, "head": pin["head"], "base": pin["base"],
                         "kind": pin["review_kind"], "pinned_at": pin["pinned_at"]})
    C.save(cdir, st)
    if os.path.exists(os.path.join(cdir, "CONTRACT.md")):
        shutil.copyfile(os.path.join(cdir, "CONTRACT.md"), os.path.join(a.dir, "CONTRACT.md"))
    with Snap(pin["generic_sha"], a.project, pin["project_sha"]) as s:
        tpl = open(os.path.join(s.gen, "templates", ("REVIEW" if pin["review_kind"] == "review" else "VERIFY") + "-zh.md"),
                   encoding="utf-8").read()
        tiers = open(os.path.join(s.gen, "templates", "TIERS-zh.md"), encoding="utf-8").read()
        cfg = s.cfg
    items = []
    for k, f in C.open_findings(st).items():
        if f["status"] != "确认":
            continue
        items.append(f"- {k}（{f.get('tier')}）{f.get('title')}\n  命令：`{f.get('cmd')}`\n  应有输出：{f.get('expected')}")
    checklist = open(os.path.join(a.dir, "CHECKLIST.md"), encoding="utf-8").read() \
        if os.path.exists(os.path.join(a.dir, "CHECKLIST.md")) else "（本次 diff 没命中清单条目）"
    values = {"单号": a.card, "完整提交哈希": pin["head"], "被审提交": pin["head"], "基点": pin["base"],
              "父": prev if pin["round"] else pin["base"], "分支": pin["ref"], "仓库": pin["repo"],
              "闸门目录": a.dir, "契约": os.path.join(a.dir, "CONTRACT.md"),
              "报告路径": os.path.join(a.dir, "REPORT.md"), "轮次": str(pin["round"]),
              "上轮必须改": "\n".join(items) or "（首轮没有上轮问题：逐条重跑契约的完成条件，看 diff）",
              "分级": tiers.strip(), "CHECKLIST.md 内容": checklist.strip()}
    out = os.path.join(a.dir, "SHEET.md")
    text = fill(tpl, cfg, values)
    if pin.get("full_reason") and pin["round"]:
        text = text.replace("\n## ", f"\n全审理由：{pin['full_reason']}\n\n## ", 1)
    open(out, "w", encoding="utf-8").write(text)
    left = sorted(set(re.findall(r"<[^<>\n]{1,30}>", re.sub(r"<!--.*?-->", "", open(out, encoding="utf-8").read(), flags=re.S))))
    print(f"第 {pin['round']} 轮，生成{'完整审阅' if pin['review_kind'] == 'review' else '验证'}单 {out}"
          + (f"；还要手填：{' '.join(left)}" if left else ""))


def check(d, quiet=False):
    pin = load_pin(d)
    if pin["status"] != "pinned":
        print(f"PIN 状态是 {pin['status']}，不能审/收")
        return 1, pin
    cur = git(pin["repo"], "rev-parse", f"{pin['ref']}^{{commit}}")
    if cur == pin["head"]:
        if not quiet:
            print(f"有效：{pin['ref']} 仍在被审提交 {cur[:9]}")
        return 0, pin
    new = git(pin["repo"], "log", "--format=%h %s", f"{pin['head']}..{cur}", check=False).splitlines()
    json.dump({"pinned": pin["head"], "now": cur, "new_commits": new,
               "found_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds")},
              open(os.path.join(d, "VOID.json"), "w"), ensure_ascii=False, indent=1)
    print(f"作废：审的是 {pin['head'][:9]}，{pin['ref']} 现在是 {cur[:9]}（审期间有新推送）。")
    for line in new or ["（不是快进：分支被改写）"]:
        print(f"     {line}")
    print("     本次复审作废，重新 pin 后重审。")
    with Snap(pin["generic_sha"], pin["project"], pin["project_sha"]) as s:
        mode = s.gates.get("pin_fixed_commit", "enforce")
    return (2 if mode == "enforce" else 0), pin


def cmd_check(a):
    return check(a.dir)[0]


def cmd_rules(a):
    pin = load_pin(a.dir)
    with Snap(pin["generic_sha"], pin["project"], pin["project_sha"]) as s:
        rc, text = s.rules(pin)
    print(f"（规则版本 通用层@{pin['generic_sha'][:9]} 项目层@{pin['project_sha'][:9]}，被审提交 {pin['head'][:9]}）")
    print(text.rstrip())
    return rc


def comment_only(pin):
    """被审提交之后的新提交是否只改了注释行（改措辞不审）。"""
    cur = git(pin["repo"], "rev-parse", f"{pin['ref']}^{{commit}}")
    if git(pin["repo"], "merge-base", pin["head"], cur, check=False) != pin["head"]:
        return None
    diff = git(pin["repo"], "diff", "-U0", pin["head"], cur, check=False)
    for line in diff.splitlines():
        if line.startswith(("+++", "---")) or line[:1] not in "+-":
            continue
        if not re.fullmatch(r"[+-]\s*(//.*|#.*)?", line):
            return None
    return cur


def cmd_accept(a):
    rc, pin = check(a.dir, quiet=a.comment_only)
    if rc and a.comment_only:
        cur = comment_only(pin)
        if not cur:
            print("     新提交不只改注释，不能免审。")
            return rc
        print(f"新提交只改注释（改措辞不审），按 {cur[:9]} 收单")
        pin["comment_only_from"], pin["head"] = pin["head"], cur
        json.dump(pin, open(os.path.join(a.dir, "PIN.json"), "w"), ensure_ascii=False, indent=1)
        os.remove(os.path.join(a.dir, "VOID.json"))
        if pin.get("card_dir"):
            card_comment_only(pin, cur)
        rc = 0
    if rc:
        return rc
    with Snap(pin["generic_sha"], pin["project"], pin["project_sha"]) as s:
        rrc, text = s.rules(pin, os.path.join(a.dir, "accept-rules.log"))
        print(f"收单规则版本 通用层@{pin['generic_sha'][:9]} 项目层@{pin['project_sha'][:9]}（pin 时固定）")
        print(text.rstrip())
        final = rrc if s.gates.get("rules", "enforce") == "enforce" else 0
        if pin.get("card_dir"):
            bad = card_accept(pin)
            for b in bad:
                print(f"处置：{b}")
            if bad and s.gates.get("dispositions_complete", "observe") == "enforce":
                final = final or 1
            elif bad:
                print("     （dispositions_complete 为 observe，只报不拦）")
        if a.report:
            r = subprocess.run([sys.executable, "-B", os.path.join(s.gen, "tools", "report_lint.py"),
                                "--gates", s.gates_file, a.report], capture_output=True, text=True)
            print(r.stdout.rstrip())
            final = final or r.returncode
    print("收单：" + ("通过" if final == 0 else "不通过"))
    return final


def card_comment_only(pin, cur):
    """免审收单：卡里这轮记的收单提交跟着换，原被审提交留在 comment_only_from。"""
    st = C.load(pin["card_dir"])
    for r in st["rounds"]:
        if r.get("n") == pin["round"]:
            r["comment_only_from"] = r["head"]
            r["head"] = cur
    C.save(pin["card_dir"], st)


def card_accept(pin):
    st = C.load(pin["card_dir"])
    bad = []
    if not any(r.get("reports") for r in st["rounds"] if r["n"] == pin["round"]):
        bad.append(f"第 {pin['round']} 轮的审阅报告还没 dispose.py ingest")
    for k, f in st["findings"].items():
        if f["status"] == "待处置":
            bad.append(f"{k} 还没处置（确认/驳回/无法核实）")
        elif f["status"] == "确认":
            bad.append(f"{k} 已确认但没关闭（要验证轮报已关闭，或机械问题 dispose.py close）")
        elif f["status"] == "无法核实":
            bad.append(f"{k} 无法核实，要用户定")
    return bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--project", required=True, help="项目层目录（git 仓库，含 project.json）")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pin")
    for k in ("--repo", "--ref", "--base", "--dir"):
        p.add_argument(k, required=True)
    p.add_argument("--cheap", action="append", default=[])
    p.add_argument("--rules-arg", action="append", default=[])
    p.add_argument("--card", help="单号；给了就按卡记轮次、冻结契约、生成审阅单")
    p.add_argument("--round", type=int)
    p.add_argument("--contract", help="任务单路径（首轮冻结为 CONTRACT.md）")
    p.add_argument("--contract-change", help="改契约时用户的原话")
    p.add_argument("--size", choices=["小", "大"])
    p.add_argument("--full-reason", help="返修轮仍要完整审阅的理由（只限新行为或重设计）")
    p.add_argument("--user-ok", help="第 3 轮或熔断条目继续返修时用户的原话")
    for n in ("check", "rules"):
        sub.add_parser(n).add_argument("--dir", required=True)
    p = sub.add_parser("accept")
    p.add_argument("--dir", required=True)
    p.add_argument("--report")
    p.add_argument("--comment-only", action="store_true", help="被审提交后只有改注释的提交时免审收单")
    a = ap.parse_args()
    self_check()
    a.project = os.path.abspath(os.path.expanduser(a.project))
    a.dir = os.path.abspath(a.dir)
    return {"pin": cmd_pin, "check": cmd_check, "rules": cmd_rules, "accept": cmd_accept}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
