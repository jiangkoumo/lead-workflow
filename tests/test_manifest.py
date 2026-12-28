"""MANIFEST.sha256 必须覆盖全部已跟踪文件，且内容与工作区一致（sync.sh 按它核对副本）。"""
import hashlib
import os
import subprocess
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_manifest():
    listed = {}
    with open(os.path.join(ROOT, "MANIFEST.sha256"), encoding="utf-8") as fh:
        for line in fh:
            line = line.rstrip("\n")
            if not line:
                continue
            digest, path = line.split("  ", 1)
            listed[path] = digest
    return listed


class T(unittest.TestCase):
    def test_manifest_up_to_date(self):
        listed = read_manifest()
        tracked = subprocess.run(["git", "-C", ROOT, "ls-files"], capture_output=True, text=True, check=True)
        tracked = {p for p in tracked.stdout.splitlines() if p != "MANIFEST.sha256"}
        self.assertEqual(sorted(tracked - set(listed)), [], "MANIFEST 漏了这些已跟踪文件")
        self.assertEqual(sorted(set(listed) - tracked), [], "MANIFEST 列了不存在或未跟踪的文件")
        stale = []
        for path in sorted(tracked):
            with open(os.path.join(ROOT, path), "rb") as fh:
                if hashlib.sha256(fh.read()).hexdigest() != listed[path]:
                    stale.append(path)
        self.assertEqual(stale, [], "这些文件改过但 MANIFEST 没重算")


if __name__ == "__main__":
    unittest.main()
