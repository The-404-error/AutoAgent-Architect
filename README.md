# AutoAgent Architect

AutoAgent Architect 把文本整理任务转成可重复执行的工作流。当前分支交付 **0.1.0-dev**，包含离线规划、SQLite 执行引擎、命令行和中文管理界面。

[English](README_EN.md) · [中文使用指南](docs/guide.md) · [参考及平台验证](docs/platforms.md) · [开发进度](PROGRESS.md)

## 运行

安装 Python 3.11 或 3.12。在仓库根目录运行以下命令。Windows 如使用 Python Launcher，可将 `python3` 改为 `py -3`。

```bash
python3 -m autoagent run examples/daily-report.json
python3 -m autoagent serve
```

第一条命令显示运行 ID。执行 `python3 -m autoagent output <ID> report` 读取日报。在同一台电脑上打开 `http://127.0.0.1:8765` 可生成、编辑和运行任务。管理页仅监听本机。

运行与定义默认保存在 `~/.autoagent/architect.db`。使用 `--db` 指定路径时，将参数放在子命令之前。项目只依赖 Python 标准库，运行案例无需模型密钥。

## 验证

```bash
python3 -B -m unittest -v
docker compose run --build --rm autoagent run examples/daily-report.json
```

五个案例的输入和验收项见[中文使用指南](docs/guide.md)。采集类案例使用模拟数据。WorkBuddy 和 DSH 提供人工交接，Codex 提供 Skill 文件与 CLI 交接。客户端原生联调仍待验证。其余验收范围见 [NEXT_TASK.md](NEXT_TASK.md)。

[MIT 许可证](LICENSE)
