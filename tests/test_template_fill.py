"""完成条件第 1 条要能被项目层配置填掉，不留 <项目层:...> 尖括号。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import gate  # noqa: E402

CFG = {"rules_cmd": ["python3", "-B", "{project}/tools/project_rules.py", "--repo", "{repo}",
                     "--base", "{base}", "--head", "{head}"],
       "run_doc": "/path/to/project-workflow/README.md",
       "build_prefix": "/path/to/build-queue.sh", "fast_ci_cmd": "/path/to/fast-ci.sh",
       "commit_rule": "，按项目约定写提交信息", "gate_cmd": "python3 gate.py --project p",
       "scratch_dir": "/tmp/wt", "review_target_cmd": "rv_target.sh", "generic_dir": "/path/to/lead-workflow"}

VALUES = {"单号": "WF-T", "分支": "fix/t", "仓库": "/data/src/x", "父": "a" * 40, "完整提交哈希": "b" * 40,
          "被审提交": "b" * 40, "基点": "a" * 40, "闸门目录": "/tmp/gate", "契约": "/tmp/c.md",
          "报告路径": "/tmp/r.md", "轮次": "0", "上轮必须改": "（无）", "分级": "（无）",
          "CHECKLIST.md 内容": "（无）", "路径": "/tmp/log", "截图目录": "/tmp/shots"}


class T(unittest.TestCase):
    def test_rules_cmd_line_is_filled(self):
        with open(os.path.join(ROOT, "templates", "TASK-zh.md"), encoding="utf-8") as fh:
            tpl = fh.read()
        out = gate.fill(tpl, CFG, VALUES)
        lines = [ln for ln in out.splitlines() if ln.startswith("1.") and "退出码 0" in ln]
        self.assertEqual(len(lines), 1, f"完成条件第 1 条没找到：\n{out}")
        line = lines[0]
        self.assertNotIn("<", line, f"还留着尖括号：{line}")
        self.assertIn("project_rules.py", line)
        self.assertNotIn("<项目层:rules_cmd", out)


if __name__ == "__main__":
    unittest.main()
