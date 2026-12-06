"""Codex skill handoff."""

def instructions():
    return {
        "mode": "skill-and-cli",
        "instructions": "确认可信工作区包含项目。按 Codex 官方 Skill 文档安装仓库的 "
                        "skills/automation-architect，再请 Codex 审查 JSON 并运行随附 CLI。"
                        "安装后仅允许在用户批准的工作目录内运行。",
        "verified": "Skill 文档与本地 CLI 已核实；未在独立 Codex 客户端验证安装和调用。",
    }
