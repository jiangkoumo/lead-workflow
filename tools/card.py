"""一张卡的状态（rounds.json）与冻结契约（CONTRACT.md），gate.py 与 dispose.py 共用。

卡目录 <cards_dir>/<单号>/：
  CONTRACT.md   首轮 pin 时冻结的任务单原文，之后每轮复审只引用它；要改须有用户原话（--contract-change）。
  rounds.json   {"card", "contract_sha256", "size", "rounds": [...], "findings": {id: {...}}, "user_ok": [...]}
    rounds：每次 pin 一项（n、dir、head、base、kind=review/verify、pinned_at）。n=0 是首轮审阅，n=k 是第 k 轮返修后的复审。
      head 是收单提交（accept --comment-only 免审收单后跟着换成新提交，原被审提交留在 comment_only_from）。
    findings：每条必须改一项：tier、title、cmd、expected、base、mechanical、round（发现于第几轮）、
      status（待处置/确认/驳回/无法核实/已关闭）、open_rounds（确认后经过几轮返修仍未关闭）、disposition、history。
"""
import datetime
import hashlib
import json
import os

OPEN = ("待处置", "确认")


def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")


def card_dir(cfg, project, card):
    base = cfg.get("cards_dir") or os.path.join(os.path.dirname(project), "cards")
    return os.path.join(base, card)


def load(cdir, card=None):
    p = os.path.join(cdir, "rounds.json")
    if os.path.exists(p):
        return json.load(open(p, encoding="utf-8"))
    return {"card": card or os.path.basename(cdir), "contract_sha256": None, "size": None,
            "rounds": [], "findings": {}, "user_ok": []}


def save(cdir, st):
    os.makedirs(cdir, exist_ok=True)
    tmp = os.path.join(cdir, "rounds.json.tmp")
    json.dump(st, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, os.path.join(cdir, "rounds.json"))


def sha256(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def open_findings(st):
    return {k: f for k, f in st["findings"].items() if f["status"] in OPEN}


def stuck(st):
    """确认后两轮返修仍没关的条目。"""
    return {k: f for k, f in st["findings"].items() if f["status"] in OPEN and f.get("open_rounds", 0) >= 2}
