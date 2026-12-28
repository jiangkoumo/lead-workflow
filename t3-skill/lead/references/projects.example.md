# 项目固定路径与 T3 环境配置示例（请复制为 `projects.md` 并填入你自己的配置）

> `projects.md` 已加入 `.gitignore`，避免提交你的本机路径、远端环境 ID 与项目 UUID。
> 可先在 T3 Code 里调用 `t3_environment_links` 与 `t3_project_list` 查出对应 ID 填入下表。

## 1. Linked T3 Environments

| 机器 | `environmentId` | 用途 |
| --- | --- | --- |
| 本机 | *(省略 `environmentId`)* | 本机专属开发 / UI / 平台实测 |
| `<remote-build-1>` | `<your-remote-env-uuid-1>` | 主力 Linux 构建与 CI 验证机 |
| `<remote-build-2>` | `<your-remote-env-uuid-2>` | 备用 Linux 构建机，主机忙时分流 |

## 2. 示例项目 A（本机）

- **T3 `projectId`**：`<your-project-uuid>`
- **产品仓库**：`/path/to/your-repo`
- **通用层**：`/path/to/lead-workflow`
- **项目层**：`/path/to/your-repo-workflow`
- **任务单固定目录**：`/path/to/your-repo-notes/tasks/`
  - 写手单：`<单号>.md`
  - 首次全量审阅单：`REV-<简称>.md`
  - 返修单：`FIX-<简称>-R<n>.md`
  - 返修增量审阅单：`REV-<简称>-R<n>.md`
  - 独立验收测试单：`TEST-<简称>.md`
- **报告、日志、热缓存目录**：`/path/to/your-repo-tmp/<小写单号>/`
- **编译排队 / 平台守卫**：*(按项目填写，例如本机重编译串行锁、独立 `CARGO_TARGET_DIR`、服务端口隔离等)*

## 3. 示例项目 B（远端构建机）

- **远端 `projectId`**：`<your-remote-project-uuid>`
- **产品仓库**：`/srv/src/your-repo`（主线 `main`）
- **通用层 / 项目层**：`/srv/work/lead-workflow`、`/srv/work/your-repo-workflow`
- **卡与闸门固定目录**：`/srv/work/cards/<单号>/`
- **编译与快速 CI 命令**：`<your-build-script>`

## 4. 模型档位（单一事实源）

全部档位（`default` / `strict-review` / `budget`）与精确 `modelSelection` 统一维护在本地 `references/model-profiles.json`（由 [model-profiles.example.json](model-profiles.example.json) 复制后按你本机 `orchestrator_capabilities` 实际可用模型填写）。
