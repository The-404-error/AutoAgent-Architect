# 从一份日报开始，我开源了一个能检查结果的自动化工具

过去我整理工作记录，通常先把聊天里零散的内容复制出来，再删掉重复项，最后补一个标题。每一步都很小，但第二天还得重新做一遍。看到社区讨论 Grok Bot 式的自动化循环后，我想试试另一种做法：把步骤留在项目里，下一次换一批数据继续跑。

我把这次尝试叫作 AutoAgent Architect。代码以 MIT 开源，当前版本是开发版 0.1.0-dev。

## 能重复执行，也得知道结果对不对

以日报为例，我给系统三样东西：任务目标，逐行的文本，以及一条我能亲自核对的验收条件。比如我要整理今天做完的工作，输入两条重复的“完成回归测试”和一条“会议待定”，最后要求结果里必须有“回归测试”。

系统生成一份 JSON。打开它能看到几个步骤：读入文本，筛选带“完成”的行，去重，检查验收词，然后生成 Markdown。删掉输入里的测试记录再运行，验收就会失败。失败结果会留在 SQLite，方便找到问题出在哪一步。工作流定义有版本快照，执行中的步骤也有检查点。

## 我试了五种报告

除了日报，还有高校招投标、无人快递车试点公告、GitHub 项目和网站更新四组练习。我为它们准备了模拟输入，所以在没有联网的情况下也能复现报告。比如无人快递车练习会保留试点公告，过滤掉一条公交线路通知。真实采集对接还没完成，案例中的“某市”和项目星数都是测试数据。

## WorkBuddy、DSH 和 Codex 怎么参与

WorkBuddy 与 DSH 可以接收导出的 JSON，由用户在对话里请它们审阅目标、步骤和验收条件。审阅后从导出内容提取 `workflow`，保存为 JSON，交给本地 Python 执行。Codex 另外有一份 `SKILL.md`，其中写了怎么生成定义、执行和核对结果。三种交接导出都在本地 CLI 验证过，客户端的原生安装、插件和定时调用还没有联调。

## 在自己电脑上试一次

1. 从 GitHub 下载仓库，切到当前开发分支，安装 Python 3.11 或 3.12。
2. 在仓库目录执行 `python3 -m autoagent run examples/daily-report.json`。Windows 安装了 Python Launcher 时可改为 `py -3`。
3. 记下输出里的 ID，再执行 `python3 -m autoagent output <ID> report` 看日报。
4. 执行 `python3 -m autoagent serve`。在同一台电脑打开 `http://127.0.0.1:8765`，填自己的文本，生成、编辑并运行。
5. 需要交接给 WorkBuddy 时执行 `python3 -m autoagent handoff workbuddy examples/daily-report.json`。DSH 和 Codex 分别将参数换为 `dsh` 和 `codex`。

使用示例无需 API Key。自动化的下一步是接入经过验证的数据来源，并将访问范围、频率和异常提示做成可审查的配置。原生平台联调和正式发布也还在路线图上。

[GitHub 开源仓库](https://github.com/The-404-error/AutoAgent-Architect) · [真实软件截图](dashboard.png)
