# 参考资料与兼容性

核查日期为 2026 年 12 月 7 日。参考项目的源码没有移入本仓库。应用运行时仅使用 Python 标准库，Python 本身依照其许可证分发。

| 来源 | 访问和版本证据 | 许可证及实际使用 |
| --- | --- | --- |
| [X 灵感链接](https://x.com/poteto/status/2123159537016533493) | 当前环境收到 HTTP 403，原文内容未能核实 | 没有使用原文内容 |
| [iamhenry 的 Gist](https://gist.github.com/iamhenry/b184da0b7bfeacee851ea549c42973ba) | HTTP 200，页面标题为 Design automation loops inspired by Poteto Twitter Article，修订页可见 `2a2fac1` | 未核实可再分发许可，未复制内容 |
| [dsh-automation](https://github.com/alpacachen/dsh-automation) | 公共归档，HEAD `0ea9d84`，最新发布页指向 `v0.3.32` | MIT，未安装 |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness) | HEAD `da0d984`，README 标为开发者预览，未见正式 GitHub 最新发布，npm 的 latest 为 `0.2.2-rc.5` | MIT，未安装，不作为运行依赖 |

## 三平台使用

导出命令为 `python3 -m autoagent handoff <codex|dsh|workbuddy> examples/daily-report.json`。三个导出均在本地 CLI 执行验证。导出对象包含工作流及人工接入说明。

- **Codex**。依照官方 Agent Skills 文档安装仓库中的 `skills/automation-architect`，在可信工作区要求 Codex 审查 JSON 并调用本地 CLI。已核实 Skill 文档存在，独立客户端安装、权限确认、云调度和 MCP 原生联调未实测。[Codex Agent Skills](https://developers.openai.com/codex/skills)
- **DeepSeek Harness**。官方 README 说明预览版采用插件架构，并给出 `npx @deepseek-ai/dsh web`。人工交接时把 JSON 提供给 DSH 审查，再将其中的 `workflow` 字段保存并用本地 CLI 运行。原生插件、MCP、定时和安装卸载未验证。[DSH 官方仓库](https://github.com/deepseek-ai/deepseek-harness)
- **WorkBuddy**。腾讯产品站及其链接的文档入口可访问。当前抓取取得页面标题，未取得足以确认接入细节的文档正文。原生 Skill、插件、MCP、调度、文件权限和云端能力均未在客户端验证。人工交接时把 JSON 提供给 WorkBuddy 审查，再通过本地 CLI 执行其中的 `workflow`。[腾讯 WorkBuddy 产品站](https://workbuddy.qq.com/) · [产品站提供的文档入口](https://www.workbuddy.cn/docs/workbuddy/)
