# T3 Code 协作特性用法模板（lead 专用）

所有工具先通过 `tool_search`（可一次合并查多个工具名）拉取 schema，再经 `tool_call` 执行。参数均已对照 T3 Code MCP schema 核对。

---

## 0. 标准 `t3_thread_launch` 模板（写手 / 验收 / 审阅 / PR 审阅）

```json
{
  "environmentId": "<远端才填，本机省略>",
  "projectId": "<查 projects.md 或 t3_project_list>",
  "title": "<单号>：<一句话目标或审阅轮次>",
  "modelSelection": "<查 model-profiles.json，必填>",
  "runtimeMode": "full-access",
  "workspaceStrategy": {
    "type": "worktree",
    "branch": "<如 feat/card-1、feat/card-1-at、review/card-1、fix/card-1-r1>",
    "baseRef": "<基点分支或被审完整SHA>",
    "startFromOrigin": false
  },
  "reviewPullRequest": "<仅外部 PR 审阅线程填 PR URL，PR 合并后自动 settle；普通卡省略>",
  "delegatedFrom": {
    "environmentId": "<协调手 environmentId>",
    "threadId": "<协调手 threadId>",
    "title": "<协调手标题>"
  },
  "outputSchema": "<见第 2 节>",
  "message": "任务单/审阅单在 <绝对路径>，读完照它做。",
  "notifyOnCompletion": true
}
```

> 独立从远端主线开新卡用 `"baseRef": "origin/main", "startFromOrigin": true`；基于本地分支、未推提交或固定 SHA 审阅用 `"startFromOrigin": false`。

---

## 1. 整批自动归组（`t3_thread_group`）

开批先调一次 `t3_thread_list(allProjects: true)` 看已有组颜色，生成新 UUID + 未占用颜色的 Lucide 图标，把**协调手自己**（省略 `threadId`）和**本批所有派出线程**（远端带 `environmentId`）用完全相同的 `group` 对象归组：

```json
{
  "environmentId": "<远端才填>",
  "threadId": "<协调手自己省略，任务线程填 threadId>",
  "action": "group",
  "group": {
    "id": "<新 UUID>",
    "name": "<短主题名，如 Wave2 Refactor>",
    "icon": { "kind": "lucide", "name": "layers", "color": "indigo" }
  }
}
```

> 改组名或图标只作用于单线程，修改须逐成员重发；换组前须先 `action: "ungroup"`。

---

## 2. 结构化交卷（`outputSchema`）

配合 `t3_thread_wait(untilOutput: true)` 直接收 JSON `output`，**免去拉取冗长对话省 token**。

### 写手 / 返修
```json
{
  "type": "object",
  "properties": {
    "status": { "type": "string", "enum": ["完成", "部分完成", "阻塞"] },
    "branch": { "type": "string" },
    "commitSha": { "type": "string" },
    "reportPath": { "type": "string" },
    "summary": { "type": "string" }
  },
  "required": ["status", "branch", "commitSha", "reportPath", "summary"]
}
```

### 独立验收用例
```json
{
  "type": "object",
  "properties": {
    "status": { "type": "string", "enum": ["完成", "部分完成", "阻塞"] },
    "branch": { "type": "string" },
    "commitSha": { "type": "string" },
    "baseFailed": { "type": "boolean" },
    "headPassed": { "type": "boolean" },
    "reportPath": { "type": "string" }
  },
  "required": ["status", "branch", "commitSha", "baseFailed", "headPassed", "reportPath"]
}
```

### 审阅 / 增量复核
```json
{
  "type": "object",
  "properties": {
    "verdict": { "type": "string", "enum": ["可合", "需返修", "作废"] },
    "reviewedSha": { "type": "string" },
    "reportPath": { "type": "string" },
    "blockingCount": { "type": "integer" },
    "nonBlockingCount": { "type": "integer" },
    "summary": { "type": "string" }
  },
  "required": ["verdict", "reviewedSha", "reportPath", "blockingCount", "summary"]
}
```

---

## 3. 原生机器负载路由（`t3_environment_read`）

派远端卡前先用 `t3_environment_links` 获取已连接构建机，再并行调 `t3_environment_read` 对比各台机器的 `machine` 负载（CPU、内存、磁盘），选较闲机器；同卡全流程留在同一台。

---

## 4. 侧边栏整理（`t3_thread_organize`）

- 开批置顶协调手：`{"action": "pin"}`（省略 `threadId`）；整批结束 `{"action": "unpin"}`。
- 单卡完成或被新返修替代：`{"threadId": "<id>", "environmentId": "<可选>", "action": "settle"}`。
- 依赖阻塞暂挂：`{"threadId": "<id>", "action": "snooze"}`（就绪后 `unsnooze`）。

---

## 5. 自动代答卡住的子线程（`t3_pending_request`）

巡检发现 `waitingForInput: true` 时：`list` → `read`：
- 路径、工具用法、既定流程问题 → 直接 `respond` 代答放行；
- 产品取舍、改契约、熔断或权限审批（`respond` 不能批权限）→ 转交用户拍板。

---

## 6. 长批定时巡检兜底（`schedule_task` / `delete_scheduled_task`）

并行 ≥2 张长耗时卡时挂一条 45 分钟低频巡检；**整批收尾或交用户拍板后必须立即 `delete_scheduled_task`**。

```json
{
  "title": "<批次名> 进度巡检",
  "bindToCurrentThread": true,
  "sendMode": "queue",
  "schedule": { "type": "interval", "everyMs": 2700000 },
  "prompt": "省 token 巡检：只调 t3_thread_list 查本批状态；无新完成且无 waitingForInput 时直接用模板 B 1 句回复，严禁逐个 t3_thread_read 仍在跑的线程。仅对已结束线程收 output/报告推进流转，对 waitingForInput 查 t3_pending_request；全部结束或交用户拍板后立即 delete_scheduled_task。"
}
```

---

## 7. 原地升配、分叉、项目钩子与 PR/CI 监听

- **原地换强模型续跑**：`t3_thread_configure({"threadId": "<id>", "modelSelection": ...})` + `t3_thread_send({"threadId": "<id>", "message": "已切高配，按返修单 <路径> 继续。", "freshContext": true})`。
- **检查点分叉**：`t3_thread_transfer({"action": "fork", "threadId": "<id>", "sourcePoint": {"type": "latest_stable"}, "title": "<新标题>"})`。
- **项目级脚本钩子**（经用户同意）：`t3_project_update` 配 `scripts`（`runOnWorktreeCreate` 软链依赖、`runOnSettle`/`stopOnSettle` 自动停服保存）。
- **用户点头推 PR 后**：`link_pull_request` + `watch_pull_request(until: "checks" | "merged")` 自动跟进 CI（失败查 `ci_logs` / `ci_rerun`），交回前 `unwatch_pull_request`。

---

## 8. 原生 Issue 联动

- **只读与侧边栏关联（随时可用）**：用 `read_issue` / `list_issues` 查 issue 状态与评论，用 `link_issue({"url": "<issue URL>", "threadId": "<可选>"})` 把在办 issue 挂到线程旁（取消用 `unlink_issue`）。
- **写操作（必须先得用户明确授权）**：`create_issue`、`comment_on_issue`、`set_issue_state` 均视为外部 GitHub 写动作，绝不未经批准自动执行。

---

## 9. 附件直发、原地切 Worktree 与远端建仓

- **发截图给目标线程（如 UI 回归 diff PNG）**：
  1. `t3_attachment_prepare_upload({"upload": {"type": "image", "name": "diff.png", "mimeType": "image/png", "sizeBytes": <字节数>}})`；
  2. 把文件原始字节 `POST` 到返回的 `uploadUrl`；
  3. `t3_thread_send_attachments({"threadId": "<id>", "message": "...", "attachments": [{"type": "image", "id": "<attachmentId>", "name": "diff.png", "mimeType": "image/png", "sizeBytes": <字节数>}]})`。
- **当前线程原地切进新 Worktree**：在项目根目录线程里聊到一半需要隔离改代码时，先 `t3_worktree_status` 确认未在 worktree，再于回合末尾调 `t3_worktree_handoff({"branch": "<分支名>", "baseRef": "<基点>", "runSetupScript": true})`，下一轮自动在 worktree 续跑。
- **远端快速克隆并建项目**：无需 SSH，在目标 `environmentId` 上先 `t3_project_clone` 再 `t3_project_create` 注册。
