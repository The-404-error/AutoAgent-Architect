# 中文使用指南

## 安装与卸载

Linux 和 macOS 可从仓库根目录执行 `./scripts/install.sh`，按脚本输出进入安装目录。执行 `./scripts/uninstall.sh` 移除安装文件，用户数据库保留。Windows 可直接在下载后的仓库目录运行 `py -3 -m autoagent --help`，卸载时移除下载目录。Linux 安装与卸载已验证。Windows 和 macOS 状态见开发进度。

无需下载 Python 包。请使用可信的 Python 安装来源。中国大陆用户可离线解压源码运行，Docker 基础镜像可由可信镜像源下载后导入。

## 运行案例

对下表每个配置执行 `python3 -m autoagent run examples/<文件名>`，记下返回的 ID。执行 `python3 -m autoagent output <ID> report` 核对报告。每份报告包含一个标题与一条去重后的记录，验收步骤必须为成功。

| 文件 | 输入 | 预期及验收 |
| --- | --- | --- |
| `shandong-tenders.json` | 模拟高校及其他单位公告 | 仅保留高校实验室设备公告 |
| `shandong-delivery.json` | 模拟试点公告及公交通知 | 仅保留无人快递车试点信息 |
| `github-trending.json` | 模拟项目星数和语言 | 仅保留 Python 项目 `sample/text-tools` |
| `website-updates.json` | 模拟新旧快照 | 仅保留图书馆开放时间更新 |
| `daily-report.json` | 样例工作日志 | 完成回归测试记录只出现一次 |

前四个案例在离线输入上验证筛选、去重和报告生成。真实采集、GitHub 星数查询和网站快照比较仍在后续范围。

## 任务与调度

在管理页输入目标、逐行数据和验收文本，生成报告工作流。编辑 JSON 后可手动执行。多步骤默认串行。显式设置 `needs: []` 可开启独立分支。设置 `when_contains` 可按依赖结果中的文本条件跳过步骤。

```bash
python3 -m autoagent watch examples/daily-report.json --interval 86400
python3 -m autoagent pause 1
python3 -m autoagent resume 1
```

`watch` 使用 UTC 固定时间窗口，进程需保持运行。同一工作流版本在同一时间窗口共享事件 ID。调度器不会补齐停止期间错过的窗口。CLI 支持手动指定 `run ... --event my-id`。

## Docker 与移动浏览器

从仓库根目录运行 `docker compose run --build --rm autoagent run examples/daily-report.json`。用 `docker compose run --rm autoagent output <ID> report` 查看结果。容器默认断网，数据存储于 Compose 命名卷。

管理页的窄屏布局已用 Chromium 移动视口测试。手机 Safari、iPhone 实机和公网反代未验证。当前服务绑定回环，需要另行完成可信且带身份验证的远程访问方案后，才能部署给远程用户。

## 架构

```mermaid
flowchart LR
    A[CLI 或本地中文界面] --> B[离线规划器与 JSON 校验]
    C[UTC 固定间隔调度] --> D[并行工作流执行器]
    B --> D
    D <--> E[(SQLite 版本和步骤检查点)]
    E --> F[执行记录与文本结果]
```

## 常见问题

- **为什么先填写输入和验收文本？** 当前规划器使用本地模板整理用户提供的数据，必须有输入和可检查的验收条件。
- **为什么相同事件没创建新任务？** 相同工作流版本与事件 ID 会返回既有执行记录。新任务使用新事件 ID。
- **数据库在哪？** 默认 `~/.autoagent/architect.db`。备份与恢复步骤见 [安全文档](../SECURITY.md)。

## 本地记忆

```bash
python3 -m autoagent memory save preference "日报格式" preference.txt --consent
python3 -m autoagent memory search "日报"
python3 -m autoagent memory export
python3 -m autoagent memory delete 1
```

支持 `preference`、`knowledge`、`lesson`。查询返回至多 20 条匹配记录，每条内容最多 400 个字符。常见凭据格式会被拒绝，请确保输入本身没有敏感信息。导出包含完整笔记，删除不会清理已有备份或先前导出。

## Cron、版本和备份

使用 `python3 -m autoagent watch examples/daily-report.json --cron '0 1 * * 1-5'` 在工作日北京时间 09:00（UTC 01:00）运行。支持五字段数字语法和分钟级幂等，调度进程停止期间不会补跑。

`python3 -m autoagent versions` 列出最近的版本。用 `python3 -m autoagent run-version <版本 ID>` 重跑该版本。既有运行的版本不会被更改。要将某个版本用于后续配置，请按实际部署更新调度定义。

使用 `python3 -m autoagent backup backup.db` 创建 SQLite 一致性备份，已存在的目标会被拒绝。用 `--db backup.db` 可检查或使用已恢复的数据库。

## 本机 Webhook

用受保护的环境变量 `AUTOAGENT_WEBHOOK_KEY` 注入至少 32 字节的密钥，再用
`python3 -m autoagent serve --webhook-workflow examples/daily-report.json` 启动。默认关闭。

调用方发送 `POST /webhook`，请求体为 `{"id":"事件的稳定 ID"}`。请求头
`X-AutoAgent-Timestamp` 是当前 Unix 秒数，`X-AutoAgent-Signature` 是 HMAC-SHA256
的十六进制结果，签名数据依次为时间戳、ASCII 点和原始请求体字节。五分钟之外的时间戳会被拒绝。
重复事件复用执行记录。事件数据只能携带 ID，执行的工作流由操作者启动服务时选定。

## JSON 与 CSV 文本

可用 `note` 提供 JSON 对象、对象数组或带表头的 CSV 文本，随后用
`json_field` 或 `csv_column` 提取字段。提取步骤的 `value` 为字段名。
字段不存在、CSV 列数不一致或数据格式错误会让步骤失败。输入只作为文本解析。

## 失败复盘

用 `python3 -m autoagent feedback <运行 ID>` 查看失败原因、同版本中该步骤的失败运行数和建议。复盘不会直接改写工作流。确认更改后另存定义，成功运行时会保留新的版本快照。

如果企业代理使用自有 CA，可用 Docker BuildKit 的构建挂载传入可信 CA，
例如 `docker build --secret id=build_ca,src=/path/to/trusted-ca.pem -t autoagent-architect-autoagent .`。
构建后使用 `docker compose run --rm autoagent run examples/daily-report.json`。

## 紧急停止

运行 `python3 -m autoagent emergency stop`，阻止当前数据库中的任务继续推进。正在提交的步骤批次先完成，然后暂停。此开关跨进程保留。执行
`python3 -m autoagent emergency clear` 解除后，通过 `resume` 明确恢复暂停任务。
