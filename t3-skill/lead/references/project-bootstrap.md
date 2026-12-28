# 新项目 2 分钟接入闸门（极简项目层）

`gate.py` 要求 `--project <项目层>` 是一个独立的本地 git 仓库（无需远程、不推送），里面放 `project.json` 和 `checklist.json`。

## 1. 创建目录与最小配置

```bash
PROJ="$HOME/work/<项目名>-workflow"
mkdir -p "$PROJ"
```

写入 `$PROJ/project.json`（按项目替换 `<…>`，没有的命令可留空数组或省略 `rules_cmd`）：

```json
{
  "name": "<项目名>",
  "generic_dir": "/path/to/lead-workflow",
  "cards_dir": "<项目层目录>/cards",
  "hotspots": [],
  "checklist": "checklist.json",
  "default_cheap": [
    "<便宜检查命令，例如 npm run typecheck 或 cargo check>"
  ],
  "gates": {
    "rules": "observe",
    "report_six_sections": "observe",
    "task_lint_size": "observe",
    "task_lint_scope_out": "observe",
    "inflight_conflict": "observe"
  },
  "gate_cmd": "python3 -B /path/to/lead-workflow/tools/gate.py --project <项目层目录>",
  "build_prefix": "",
  "run_doc": "<项目 README 或运行说明绝对路径>",
  "scratch_dir": "/tmp/<项目名>-rv",
  "review_target_cmd": "echo /tmp/<项目名>-target",
  "fast_ci_cmd": "<快速测试命令>",
  "commit_rule": "（提交说明清晰准确，不带多余 trailer）",
  "status_log": "<项目层目录>/STATUS.md"
}
```

> 跑通 1–2 张卡确认无误拦后，再把 `gates` 里想严管的项删掉或改成 `"enforce"`（其余自动继承通用层 `gates.default.json`）。

写入 `$PROJ/checklist.json`（顶层对象含 `items` 数组，`keywords` 为正则字符串列表；先放空数组或 1–2 条真实踩过的坑，日后按坑追加）：

```json
{
  "items": [
    {
      "id": "CK-01",
      "weight": 10,
      "paths": ["src/**"],
      "keywords": ["timeout", "mutex", "lock"],
      "text": "涉及超时或锁时，核对错误路径与异常退出是否释放资源且不静默吞错。",
      "source": "初始通用条目"
    }
  ]
}
```

## 2. 初始化提交

`gate.py` 只认项目层已提交的版本，建完立刻做一次本地提交：

```bash
git -C "$PROJ" init
git -C "$PROJ" add project.json checklist.json
git -C "$PROJ" commit -m "init project workflow config"
```

之后把 `cards/` 写进 `$PROJ/.gitignore`，卡运行产物就不会弄脏项目层工作区。
