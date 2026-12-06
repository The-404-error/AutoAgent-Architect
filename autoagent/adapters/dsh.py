"""DSH portable handoff for the developer-preview platform."""

def instructions():
    return {
        "mode": "manual-json",
        "instructions": "在 DSH 对话中使用导出的 JSON 作为任务定义，请其整理或审查文本步骤。"
                        "保存 workflow 字段到 JSON 文件，再通过本地 Python CLI 执行。",
        "verified": "本地 CLI 已验证。未安装或运行 DSH，未接入原生插件、MCP 或调度。",
    }
