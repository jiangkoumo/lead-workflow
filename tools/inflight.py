#!/usr/bin/env python3
"""派单前查并行冲突：计划改动的路径和在跑 worktree 已改的路径有没有重叠。

用法：inflight.py --repo <仓库> --base <主线分支或提交> [--self <本单 worktree>] [--hotspot <路径> ...] <路径> ...
- 在跑 worktree：`git worktree list` 里除主 checkout 和 --self 以外的每个 worktree。
  它的改动 = 相对 merge-base(--base, HEAD) 的已提交改动 + 未提交改动。
- 路径按前缀比：计划写目录就算目录下全部文件。热点文件（如 Cargo.lock、lib.rs）两边都碰就算重叠，哪怕改的是不同位置。
有重叠退出码 1，列出 worktree、分支和重叠文件；没有退出码 0。
"""
import argparse
import subprocess
import sys


def git(repo, *a):
    r = subprocess.run(["git", "-C", repo, "--no-pager", *a], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def worktrees(repo):
    out, cur = [], {}
    for line in git(repo, "worktree", "list", "--porcelain").splitlines() + [""]:
        if not line:
            if cur:
                out.append(cur)
            cur = {}
        elif " " in line:
            k, v = line.split(" ", 1)
            cur[k] = v
        else:
            cur[line] = True
    return out[1:]  # 第一个是主 checkout


def changed(wt, base):
    mb = git(wt, "merge-base", base, "HEAD").strip()
    files = set(git(wt, "diff", "--name-only", f"{mb}..HEAD").split()) if mb else set()
    for line in git(wt, "status", "--porcelain").splitlines():
        files.add(line[3:].split(" -> ")[-1].strip())
    return {f for f in files if f}


def overlap(plan, files, hotspots):
    hit = set()
    for p in plan:
        p = p.rstrip("/")
        for f in files:
            if f == p or f.startswith(p + "/") or p.startswith(f + "/"):
                hit.add(f)
    for h in hotspots:
        if h in files and any(h == p or h.startswith(p.rstrip("/") + "/") for p in plan):
            hit.add(h)
    return sorted(hit)


def check(repo, base, plan, me=None, hotspots=()):
    found = []
    for w in worktrees(repo):
        path = w.get("worktree")
        if me and path.rstrip("/") == me.rstrip("/"):
            continue
        if w.get("prunable"):
            continue
        hit = overlap(plan, changed(path, base), hotspots)
        if hit:
            found.append((path, w.get("branch", "(detached)").replace("refs/heads/", ""), hit))
    return found


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--base", required=True)
    ap.add_argument("--self")
    ap.add_argument("--hotspot", action="append", default=[])
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args()
    found = check(a.repo, a.base, a.paths, a.self, a.hotspot)
    for path, br, hit in found:
        print(f"重叠：{path}（{br}）：{' '.join(hit[:8])}" + (f" 等 {len(hit)} 个" if len(hit) > 8 else ""))
    print("无重叠，可以并行" if not found else "有重叠：排在它后面，或拆开路径再派")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
