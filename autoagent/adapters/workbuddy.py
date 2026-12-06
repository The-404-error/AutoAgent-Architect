"""WorkBuddy portable handoff that uses an operator-controlled runner."""

def instructions():
    return {
        "mode": "manual-json",
        "instructions": "将导出的 JSON 提供给 WorkBuddy 审查目标和验收条件。"
                        "保存 workflow 字段到 JSON 文件，再通过本地 Python CLI 执行。",
        "verified": "本地 CLI 已验证，未验证 WorkBuddy 客户端导入、插件和调度。",
    }
