"""ingest 要把报告记到它所属的那一轮，不是记到最近一次 pin 的轮次。"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DISPOSE = os.path.join(ROOT, "tools", "dispose.py")

REPORT = ("# 审阅报告\n\n结论一段。\n\n```findings\n"
          '{"findings": [], "non_blocking": [{"tier": "\u4f4e", "title": "\u5c0f\u4e8b"}], "carried": []}\n'
          "```\n")


def round0(n, head):
    return {"n": n, "dir": f"/gate/r{n}", "head": head, "base": "b" * 40,
            "kind": "review" if n == 0 else "verify", "pinned_at": "2026-01-01T00:00:00+00:00"}


class T(unittest.TestCase):
    def test_report_goes_to_its_own_round(self):
        tmp = tempfile.mkdtemp(prefix="wf-dispose-")
        card = os.path.join(tmp, "cards", "WF-T")
        os.makedirs(card)
        st = {"card": "WF-T", "contract_sha256": None, "size": "\u5c0f", "user_ok": [],
              "rounds": [round0(0, "a" * 40), round0(1, "c" * 40)], "findings": {}}
        with open(os.path.join(card, "rounds.json"), "w", encoding="utf-8") as fh:
            json.dump(st, fh)
        gate_dir = os.path.join(tmp, "gate-r1")
        os.makedirs(gate_dir)
        pin = {"repo": "/repo", "ref": "main", "head": "c" * 40, "base": "a" * 40,
               "card": "WF-T", "card_dir": card, "round": 1, "status": "pinned"}
        with open(os.path.join(gate_dir, "PIN.json"), "w", encoding="utf-8") as fh:
            json.dump(pin, fh)
        # 先 pin 了下一轮（第 2 轮），再 ingest 第 1 轮的报告
        st["rounds"].append(round0(2, "d" * 40))
        with open(os.path.join(card, "rounds.json"), "w", encoding="utf-8") as fh:
            json.dump(st, fh)
        report = os.path.join(tmp, "REPORT.md")
        with open(report, "w", encoding="utf-8") as fh:
            fh.write(REPORT)

        r = subprocess.run([sys.executable, "-B", DISPOSE, "ingest", "--dir", gate_dir, "--report", report],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(card, "rounds.json"), encoding="utf-8") as fh:
            by_n = {x["n"]: x for x in json.load(fh)["rounds"]}
        self.assertEqual(by_n[1].get("reports"), [os.path.abspath(report)])
        self.assertEqual(by_n[1].get("non_blocking"), 1)
        self.assertNotIn("reports", by_n[2])
        self.assertNotIn("non_blocking", by_n[2])


if __name__ == "__main__":
    unittest.main()
