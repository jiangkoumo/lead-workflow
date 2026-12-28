# lead-workflow（通用闸门层 + T3 Code `lead` 协调手 Skill）

[English README](README.md)

一套**零第三方依赖**的多 Agent 派单、审阅与收单通用闸门工具，配合面向 **T3 Code 独立顶层线程编排**的 `lead` 协调手 Skill。项目专属配置（运行说明、踩坑清单、编译队列、检查命令、任务目录）放在各自的项目层仓库，不与通用层混写。

---

## 目录结构

- `t3-skill/lead/`：T3 Code 独立顶层 thread 协调手 Skill（渐进加载、三档策略、低耦合高聚合拆卡准则、可切换模型档位模板、5 套防超载回复模板、`html_render` 图表规范、T3 原生协作特性用法），详见 [t3-skill/README.md](t3-skill/README.md)。
- `templates/TASK-zh.md`：写代码/修复/返修单模板（规模、可运行的完成条件、开工前复述、设计、计划改动路径、四类范围外、六段交卷）。
- `templates/REVIEW-zh.md`：完整审阅单模板（复现核对、固定提交、先 `check`、以冻结契约为准、只对照命中清单条目）。
- `templates/VERIFY-zh.md`：返修增量验证单模板（只核对上轮必须改是否关闭、只报返修引入/加重/掩盖的问题）。
- `templates/TIERS-zh.md`：六级严重度与 `findings` 结构化 JSON 块格式（`pin` 生成审阅单时自动嵌入）。
- `tools/gate.py`：复审与收单闸门（`pin` / `check` / `rules` / `accept`）；带 `--card` 时按卡记轮次、冻结契约、2 轮熔断、生成 `SHEET.md`。
- `tools/card.py`：卡目录（`CONTRACT.md`、`rounds.json`）读写。
- `tools/findings.py`：解析并校验审阅报告末尾的 `findings` 块。
- `tools/dispose.py`：协调手处置意见（`ingest` / `set 确认|驳回|无法核实` / `close 机械问题` / `list`）。
- `tools/inflight.py`：派单前比对「计划改动路径」与在跑 worktree，拦截并发写冲突。
- `tools/checklist.py`：按 diff 从项目清单里抽取命中条目（最多 10 条，按权重排序）。
- `tools/task_lint.py`：派单前任务单/审阅单/验证单静态检查。
- `tools/report_lint.py`：写手交卷六段报告检查。
- `gates.default.json`：各检查默认 `observe` / `enforce` 档位。
- `manifest.sh` / `sync.sh`：生成校验清单与多机同步核对。
- `.githooks/pre-commit`：提交前自动重算并暂存 `MANIFEST.sha256`（启用一次 `git config core.hooksPath .githooks`）。

---

## 核心闭环

1. **拆卡与派单**：按 [decomposition.md](t3-skill/lead/references/decomposition.md) 守「高聚合防过碎 + 代码写集与隐性资源双正交 + 难易分层选模」，用 `TASK-zh.md` 写单并过 `task_lint.py --project <项目层> --inflight-repo <仓库> --inflight-base <主线>` 后派独立写手线程。
2. **写手交卷**：报告首行写 `完成/部分完成/阻塞`，按六节写清变更理由、做了什么、变更范围、取舍、影响范围、验证结果与复验方法；原始长日志落 `logs/*.log`，报告本体控制在 ≤ 15 KB。
3. **固定提交进审阅**：`gate.py pin --card <单号> --contract <任务单> [--size 小|大]` 冻结被审提交 SHA 与 `CONTRACT.md`，先跑规则和便宜检查（不过直接打回），按轮次生成 `SHEET.md`（首轮大卡 `REVIEW`，小卡与第 1 轮返修起一律 `VERIFY`）。
4. **跨厂商复现审阅**：审阅者使用与写手不同厂商的模型，在隔离副本实跑验证；每条必须改带可重跑命令、实际/应有输出及基点对照结果，文末附 `findings` JSON 块。审阅期间分支有新提交即作废重 `pin`。
5. **三态处置与熔断**：协调手 `dispose.py ingest` 后亲自复核每条阻断，用 `dispose.py set` 给 `确认` / `驳回`（事实带反引号命令输出，或 `--scope 基点已有|范围外|契约外新保证|同根因:<id>`；回归不可按范围驳回） / `无法核实`（交用户）；机械问题核对后直接 `dispose.py close --mechanical`。同一条确认后两轮返修仍未关或进入第 3 轮触发熔断，必须停下由用户决策（`--user-ok`）。
6. **收单**：`gate.py accept` 复核分支未动、用 `pin` 时固定版本的规则判、查每条必须改已处置关闭、检六段报告。

---

## 快速接入

### 1. 克隆并自检

仅需 Python 3.9+ 与 `git`：

```bash
git clone https://github.com/jiangkoumo/lead-workflow.git ~/lead-workflow
cd ~/lead-workflow
git config core.hooksPath .githooks
python3 -B -m unittest discover -s tests -v
```

### 2. 配置并安装 T3 Code `lead` Skill

```bash
cd ~/lead-workflow/t3-skill/lead/references
cp projects.example.md projects.md
cp model-profiles.example.json model-profiles.json
# 按你自己的 T3 projectId / environmentId / 模型目录填写上述两份本地文件（已加入 .gitignore）

SRC="$HOME/lead-workflow/t3-skill/lead"
ln -sfn "$SRC" "$HOME/.agents/skills/lead"
ln -sfn "$SRC" "$HOME/.gemini/config/skills/lead"
ln -sfn "$SRC" "$HOME/.claude/skills/lead"
ln -sfn "$SRC" "$HOME/.codex/skills/lead"
ln -sfn "$SRC" "$HOME/.pi/agent/skills/lead"
```

### 3. 给新项目建 2 分钟项目层

详见 [project-bootstrap.md](t3-skill/lead/references/project-bootstrap.md)。建好本地 `project.json` 与 `checklist.json` 并 `git commit` 后即可跑完整闸门：

```bash
python3 -B ~/lead-workflow/tools/gate.py --project <项目层> pin \
  --repo <仓库> --ref <分支> --base <基点> --dir <闸门目录> --card <单号> --contract <任务单>
python3 -B ~/lead-workflow/tools/dispose.py ingest --dir <闸门目录> --report <审阅报告>
python3 -B ~/lead-workflow/tools/dispose.py set --dir <闸门目录> --id R0-F1 --verdict 确认
python3 -B ~/lead-workflow/tools/gate.py --project <项目层> check  --dir <闸门目录>
python3 -B ~/lead-workflow/tools/gate.py --project <项目层> accept --dir <闸门目录> --report <写手报告>
```

---

## 关键设计原则

- **检查放在任务改不到的地方**：通用层与项目层都是 git 仓库，闸门只认 `pin` 时两层已提交版本（`git archive` 只读快照），工作区未提交改动不算数。
- **观察/拦截渐进切换**：新检查先在 `gates.default.json` 或项目层 `project.json` 设为 `observe`，稳定无误拦后再切 `enforce`。
- **提示词只写路径，不贴全文**：任务单落固定目录文件，起线程 `message` 只写一句「任务单在 `<绝对路径>`，读完照它做」。
- **核对式措辞**：单子用平实工程名与核对式说法，通过 `task_lint.py` 禁用词检查，避免误触模型安全过滤。

---

## 开源协议

[MIT](LICENSE)
