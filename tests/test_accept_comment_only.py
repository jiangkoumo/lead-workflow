"""accept --comment-only 免审收单后，PIN.json 与 rounds.json 记的收单提交要一致，原被审提交留档。"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def git(repo, *args):
    return subprocess.run(["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@t", *args],
                          capture_output=True, text=True, check=True).stdout.strip()


def init_repo(path, files):
    os.makedirs(path, exist_ok=True)
    git(path, "init", "-q")
    git(path, "checkout", "-q", "-b", "main")
    write(path, files)
    git(path, "add", "-A")
    git(path, "commit", "-q", "-m", "init")
    return git(path, "rev-parse", "HEAD")


def write(repo, files):
    for name, body in files.items():
        with open(os.path.join(repo, name), "w", encoding="utf-8") as fh:
            fh.write(body)


class T(unittest.TestCase):
    def test_card_follows_comment_only_accept(self):
        tmp = tempfile.mkdtemp(prefix="wf-accept-")
        # 假通用层：拷真的 tools 与档位，闸门脚本在里面跑（gate.py 要求自身已提交）
        gen = os.path.join(tmp, "generic")
        os.makedirs(gen)
        shutil.copytree(os.path.join(ROOT, "tools"), os.path.join(gen, "tools"),
                        ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(os.path.join(ROOT, "gates.default.json"), os.path.join(gen, "gates.default.json"))
        gen_sha = init_repo(gen, {})
        proj = os.path.join(tmp, "project")
        proj_sha = init_repo(proj, {"project.json": '{"name": "T"}\n'})
        repo = os.path.join(tmp, "repo")
        head0 = init_repo(repo, {"a.py": "# 说明\nx = 1\n"})
        write(repo, {"a.py": "# 说明改了个措辞\nx = 1\n"})
        git(repo, "commit", "-qam", "只改注释")
        head1 = git(repo, "rev-parse", "HEAD")
        self.assertNotEqual(head0, head1)

        card = os.path.join(tmp, "cards", "WF-T")
        os.makedirs(card)
        with open(os.path.join(card, "rounds.json"), "w", encoding="utf-8") as fh:
            json.dump({"card": "WF-T", "contract_sha256": None, "size": "小", "user_ok": [],
                       "rounds": [{"n": 0, "dir": "/gate/r0", "head": head0, "base": head0,
                                   "kind": "review", "pinned_at": "2026-01-01T00:00:00+00:00",
                                   "reports": ["/tmp/REPORT.md"]}],
                       "findings": {}}, fh)
        gate_dir = os.path.join(tmp, "gate-r0")
        os.makedirs(gate_dir)
        with open(os.path.join(gate_dir, "PIN.json"), "w", encoding="utf-8") as fh:
            json.dump({"repo": repo, "ref": "main", "head": head0, "base": head0, "generic_sha": gen_sha,
                       "project": proj, "project_sha": proj_sha, "rules_args": [], "cheap": [],
                       "status": "pinned", "card": "WF-T", "card_dir": card, "round": 0,
                       "review_kind": "review"}, fh)

        r = subprocess.run([sys.executable, "-B", os.path.join(gen, "tools", "gate.py"), "--project", proj,
                            "accept", "--dir", gate_dir, "--comment-only"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        with open(os.path.join(gate_dir, "PIN.json"), encoding="utf-8") as fh:
            pin = json.load(fh)
        with open(os.path.join(card, "rounds.json"), encoding="utf-8") as fh:
            rnd = json.load(fh)["rounds"][0]
        self.assertEqual(pin["head"], head1)
        self.assertEqual(rnd["head"], head1, "rounds.json 还记着旧提交")
        self.assertEqual(rnd.get("comment_only_from"), head0, "原被审提交没留档")


if __name__ == "__main__":
    unittest.main()
