---
name: lead
description: "在 T3 Code 里由当前顶层 thread 作为协调手，以独立顶层 thread（t3_thread_launch）运行 lead-workflow 的派单—写手—独立验收—固定提交审阅—处置—收单闭环。用户输入 `$lead`、`/lead`、`lead:`、`lead：` 或说用 lead / 按 workflow 拆卡、写任务单、派单、跑闸门、跨厂商复审、返修或收单时启用。"
---

# lead：T3 Code 独立 Thread 派单与闸门闭环

通用层根目录 `$G`（即本仓库本地路径，例如 `~/lead-workflow`，含 `templates/`、`tools/`、`gates.default.json`）。

> **核心形态**：写手、独立验收、审阅、返修**一律用 `t3_thread_launch` 起独立顶层 thread**，**不用 `delegate_task` 子代理**，也不拉原生 subagent 代替派单。协调手**只指挥不亲自写业务代码或跑重编译/全量测试/benchmark**；但 **≤ 1 分钟轻量只读/运维杂活**（查盘余/槽位、删旧目录/worktree、`git fetch`）直接顺手执行，**不写单、不起独立线程**（仅耗时较长的远端环境搭建/批量同步才派轻量独立线程）。

## 按需加载参考（渐进读取，省 Token）

不要开场把下列文件全读进上下文，**用到哪份读哪份**：
- [decomposition.md](references/decomposition.md)：低耦合高聚合拆卡准则、隐性资源解耦、波次编排、开派 4 问自检与报告瘦身规矩（仅在 S0 拆卡/多卡并行时读）。
- `references/projects.md`（首次使用由 [projects.example.md](references/projects.example.md) 复制填写）：各项目 `projectId`、`environmentId`、固定任务单/报告目录、编译排队与平台专属守卫（开批只读目标项目那一节）。
- `references/model-profiles.json`（首次使用由 [model-profiles.example.json](references/model-profiles.example.json) 复制填写）：可切换模型档位单一事实源（`default` / `strict-review` / `budget`；开批读 1 次）。
- [t3-features.md](references/t3-features.md)：`t3_thread_launch` 标准 payload、`outputSchema`、归组/巡检/代答/Issue 联动/PR 审阅/附件直发/Worktree 原地迁移模板（首次派单或用到对应特性时读）。
- [reply-style.md](references/reply-style.md)：5 套固定填空回复模板（A–E）与 `html_preview`/`html_render` 图表规范。
- [project-bootstrap.md](references/project-bootstrap.md)：仅在接入**未登记新项目**时读。
- [ACCEPT-TEST.md](templates/ACCEPT-TEST.md)：仅在**完整隔离档**派独立验收用例时读。

## 先选档位（4 档，按风险走最轻路径）

| 档位 | 适用场景 | 执行路径 |
| --- | --- | --- |
| **Tier 0：直出免审档** | 纯文档/README/注释/typo/格式化；或单文件逻辑 diff **≤ 15 行**的显而易见修补（**一票否决**：凡动锁/并发、持久化格式、公共 API/CLI 契约、权限安全，绝不走本档） | 1 个轻线程（快模型）改完 + 跑过定向单测/lint 交卷，协调手扫完 `git diff` 直接收单（**免审**，0 `REV`/0 `TEST`；纯文档/单行注释且无需编译时协调手可直接顺手改完汇报）。 |
| **Tier 1：轻量档** | 1–3 文件常规小修、无项目层新仓 | 精简单（≤ 50 行）→ 写手 → 仅在难以一眼看穿时起 1 次轻量跨厂商 `VERIFY`。 |
| **Tier 2：标准快车道（默认）** | 80% 常规功能/Bugfix/PR、多任务并行 | `S1` 精简单（≤ 80 行）+ `task_lint` → `S2` 写手（编码+自测）→ `S4` 固定提交 + **1 次跨厂商审阅**（顺手跑反转探针，不单开 `TEST-*`/`EV-*`）→ `S5` 处置/返修 → `S6` 收单。 |
| **Tier 3：完整隔离档（仅高风险）** | 核心并发/锁/超时、持久化格式、高回归大卡 | 标准快车道 + `S1` 必写「设计（线程/锁所有权）」+ `S3` 独立验收用例 thread（旧头失败、新头通过）+ 首轮全量审阅 + `checklist.py` 核对。 |

## 硬规矩

1. **显式模型选型 + 跨厂商**：`t3_thread_launch` 必传 `modelSelection`（读 `references/model-profiles.json` 的 `active` 或用户口头指定档位，全批开头对照 `orchestrator_capabilities` 1 次）。写手、验收、审阅严格跨厂商（同厂自动切至 `review` 备选厂商）。
2. **`message` 只写路径，不贴全文**：写手/返修单写 `任务单在 <绝对路径>，读完照它做。`；审阅单写 `审阅单在 <绝对路径>，读完照它做。` 对容易把慢命令丢后台后提前结束回合的 runner，单子开头保留【跑命令的硬规矩】。
3. **禁止手动建 checkout**：统一由 `t3_thread_launch` 的 `workspaceStrategy` 托管 worktree（独立新卡 `startFromOrigin: true`，本地基点/固定 SHA 用 `false`）。
4. **独立验收 + 固定提交 + 真证据**：写手不写自己的验收测试，不得删测试/放宽断言/加 ignore；审阅盯死固定 SHA（审期间分支有新提交则作废重审）；每条阻断带可重跑命令、实际/应有输出并在基点对照区分回归与既有问题。
5. **返修增量复核 + 2 轮熔断（先质疑前提）**：返修后一律新起跨厂商增量审阅 thread（`VERIFY`），不发回原审阅者；同条两轮未关或进入第 3 轮，立刻停下先写明并证伪隐含前提（Attack the Premise），按模板 D 给用户 3 选 1（① 接受现状记已知限制 / ② 改契约或重拆 / ③ 再修一轮）。
6. **可逆推进不阻塞人 & 外部写操作红线**：**只对不可逆动作暂停等用户**（`git push`、开 PR、建/评/改 GitHub Issue、删数据、熔断或产品取舍）；本地可逆流转（写手交卷→进审阅、明确阻断→R1 返修、合前 `main` 复测）**先推进再汇报**，不每步停下等人确认。单子用平实工程名并过 `task_lint.py`；子线程不得自行 settle 任何 thread。
7. **本机重负载防撞车**：派本机重编译、性能实测或共享系统资源卡前先 `t3_thread_list(settled: false)` 确认无活跃 benchmark 或重编译线程，有则串行排后；中断重编译/测试后必清残留孤儿构建进程与临时挂载。
8. **回复简短克制**：每次回复直接照套 [reply-style.md](references/reply-style.md) 的模板 A–E，不贴 40 位 SHA / 原始日志 / `diff --stat` 全表；引用 thread 必用原样 `link`；数据对比或多卡总览优先 `html_preview` → `html_render` 出图。
9. **省 Token 运行红线**：
   - `tool_search` 一次合查所需工具名；`orchestrator_capabilities` 全批只查 1 次；
   - 回收子线程结果优先用 `outputSchema` + `t3_thread_wait(untilOutput: true)` 或直接读报告文件 `$OUT/REPORT.md`；需要读对话时用 `t3_thread_read(view: "messages", limit: 6, maxCharsPerItem: 1500)`，**严禁**对正常线程拉 `view: "activity"` 全量工具过程；
   - 写单/审阅单要求长日志落 `$OUT/logs/*.log`，报告本体控制在 ≤ 15 KB（每条摘录 ≤ 15 行）；
   - 巡检只调 `t3_thread_list`，对仍在跑且无 `waitingForInput` 的线程**绝不逐个 `t3_thread_read`**。
10. **防过度流程（提速红线，详单见 [decomposition.md](references/decomposition.md)）**：
   - **免审白名单**：研究/评论/文档草稿与纯调研由协调手自核，**禁开跨厂商 `REV`/`VERIFY`**；无冲突或机械 Rebase/Sync 过 CI 即免审（仅解实质逻辑冲突 >30 行才派 1 次轻量 `VERIFY`）；
   - **砍冗余中间线程**：不再每 PR 单开 `EV-*` 线程（写手终态顺手出，或推送前聚合成 1 个 `EV-BATCH`）；能独立合入的 PR **单发快合**，不在本地攒多分支与 `main` 反复撞冲突；
   - **任务单限长 ≤ 80 行（≤ 5 KB）+ 最小改动/造杠杆脚本**：只写目标、基点/SHA、验收命令、范围外、报告路径（公共规矩写 1 行引用）；写手遵循最小 diff 偏置（先删后加、不为单次调用新造抽象）；重复跑的多步骤验证/证据先沉淀为 1 个可重跑脚本（Build the Lever），同错犯两次即编码进 `task_lint`/规则。

## T3 协作能力速查（模板见 [t3-features.md](references/t3-features.md)）

- **派单标配**：`notifyOnCompletion: true` + `delegatedFrom` + `outputSchema` + `t3_thread_group`（整批同组）；审外部 PR 时加 `reviewPullRequest`（合后自动 settle）。
- **调度与跟进**：远端派单前并行 `t3_environment_read` 选闲机；开批 `pin`、收尾 `settle`、暂挂 `snooze`（`t3_thread_organize`）；遇 `waitingForInput` 用 `t3_pending_request` 代答规矩类或转交决策类；≥2 张长卡挂 45 分钟 `schedule_task`（收尾必 `delete_scheduled_task`）。
- **进阶联动**：`read_issue` / `link_issue` 关联在办 issue；`t3_thread_configure` + `freshContext: true` 原地升配模型或 `t3_thread_transfer(fork)` 分叉；UI 验收可用 `t3_attachment_prepare_upload` + `t3_thread_send_attachments` 直发对比截图；根目录线程需切隔离用 `t3_worktree_handoff`；远端新仓用 `t3_project_clone` + `t3_project_create`；用户点头推 PR 后挂 `link_pull_request` + `watch_pull_request` + `ci_logs`/`ci_rerun`。

---

## 闭环步骤（S0–S6）

记号：`$G` 通用层，`$P` 项目层，`$R` 产品仓，`$TASKS` 项目固定任务单目录，`$OUT` 报告/日志目录（见 `references/projects.md`）。

### S0 开批准备、对齐与拆卡
1. 对齐目标、基点分支/SHA、验收标准与范围外；多卡按 [decomposition.md](references/decomposition.md)（高聚合防过碎、代码写集 + 隐性资源双正交、难易分层选模、按波次分批、过 4 问自检）出拆卡清单，用户点头后开派。
2. 开批编排：`t3_thread_organize(pin)` → `t3_thread_group` 建组并加自己 → 远端并行 `t3_environment_read` 定机 → 若需前置清挂载/同步/搭环境，先派 1 个轻量独立线程去目标机本地完成 → ≥2 张长耗时卡挂 45 分钟 `schedule_task` 巡检。

### S1 写单并过 Lint
照 `$G/templates/TASK-zh.md` + 项目专属约束写单到 `$TASKS/<单号>.md`，跑派前检查：
```bash
python3 -B "$G/tools/task_lint.py" [--project "$P"] \
  --inflight-repo "$R" --inflight-base <基点> "$TASKS/<单号>.md"
```
`FAIL` 先修单；`inflight` 报重叠就排后。

### S2 起独立写手 Thread
按 [t3-features.md](references/t3-features.md) 第 0 节模板调用 `t3_thread_launch`（显式 `modelSelection`、写手 `outputSchema`、`delegatedFrom`、`notifyOnCompletion: true`），启动后立即 `t3_thread_group` 归组，按模板 A 回复用户并等待自动唤醒。

### S3 写手交卷与独立验收（完整隔离档必做）
1. 收回 `output` 并查 `$OUT/REPORT.md`（可跑 `python3 -B "$G/tools/report_lint.py" "$OUT/REPORT.md"`），核对提交规范、无未授权 push。
2. **独立验收用例**（完整隔离档/大卡）：按 [ACCEPT-TEST.md](templates/ACCEPT-TEST.md) 写 `$TASKS/TEST-<简称>.md`，换跨厂商模型（`accept_test`）在 `baseRef: <写手新头SHA>` 起独立 worktree 线程，核对基点失败、新头通过后并入写手分支。

### S4 固定提交并起独立审阅 Thread
- 走 `gate.py` 的项目：
  ```bash
  python3 -B "$G/tools/gate.py" --project "$P" pin \
    --repo "$R" --ref <写手分支> --base <基点> \
    --dir "$C/gate-r<n>" --card <单号> --contract "$TASKS/<单号>.md" --size <小|大>
  ```
  补齐 `SHEET.md` 并过 `task_lint.py --kind review|verify`（无 `gate.py` 的项目同样在审阅单里固定完整 SHA 与基点对照）。
- 换**与写手不同厂商**模型（`review.full` / `review.verify`）按模板起审阅 thread（`baseRef: <被审完整SHA>`、`startFromOrigin: false`、审阅 `outputSchema`；审外部 PR 加 `reviewPullRequest`），归入同组。

### S5 处置意见与返修循环
1. 走 `gate.py` 时依次跑 `gate.py check`、`findings.py`、`dispose.py ingest`，协调手亲自复核每条阻断并用 `dispose.py set` 给三态结论（`确认` / `驳回` / `无法核实`；回归禁止按范围驳回；机械问题返修后 `dispose.py close --mechanical "..."`）。无 `gate.py` 的项目同样人工复现并区分回归/既有问题。
2. **需返修时**：写 `$TASKS/FIX-<简称>-R<n>.md` 过 `task_lint.py` → 默认新起独立返修 thread（`baseRef: <上轮SHA>`，归组；需原地升配时走 `t3_thread_configure` + `freshContext: true`）→ 返修交卷后新起跨厂商增量审阅 thread（`VERIFY`）→ 同条两轮未关或进第 3 轮触发熔断（模板 D）。

### S6 收单、解读与收尾
1. 走 `gate.py` 的跑 `gate.py accept --dir "$C/gate-r<n>" --report "<写手报告>"`（纯注释可加 `--comment-only`）。
2. 确认无未授权 push；**立刻 `delete_scheduled_task` 删掉本批巡检任务**。
3. 长细节写进 `$OUT/EXPLAIN-zh.md`，按模板 E 回复用户（性能/多卡先 `html_preview` + `html_render` 出图），等用户确认合入/推送/开 PR。
4. 用户确认收尾后：`t3_thread_organize(settle)` 批量收尾已完成子线程、`unpin` 协调手；确认不再重编后顺手清理本卡绕开 worktree 建在外部的 `*target*` / `CARGO_TARGET_DIR` 等编译产物目录（删前核对无活跃构建进程且内部无挂载；**保留**报告、日志、补丁与证据目录，防止磁盘爆满）；用户明确点头推 PR 后挂 `link_pull_request` + `watch_pull_request`（交回前 `unwatch_pull_request`）。
