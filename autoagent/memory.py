"""Opt-in local notes with exact deletion and bounded context retrieval."""

import re


SECRET_HINT = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bBearer\s+\S+|"
    r"\b(?:sk-|ghp_|github_pat_|xox[baprs]-)[A-Za-z0-9_-]{8,}|"
    r"(?:api[_ -]?key|password|access[_ -]?token|密码|密钥)\s*[:=：]\s*\S+",
    re.IGNORECASE,
)


class Memory:
    KINDS = ("preference", "knowledge", "lesson")

    def __init__(self, engine):
        self.engine = engine
        with engine.transaction() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS memory_notes (id INTEGER PRIMARY KEY, "
                "kind TEXT NOT NULL, title TEXT NOT NULL, content TEXT NOT NULL, created TEXT NOT NULL)"
            )

    def save(self, kind, title, content, *, consent=False):
        if consent is not True:
            raise ValueError("保存记忆需要显式授权")
        if kind not in self.KINDS:
            raise ValueError("未知记忆类别")
        if not isinstance(title, str) or not title.strip() or len(title) > 120:
            raise ValueError("记忆标题需要 1 到 120 字符")
        if not isinstance(content, str) or not content.strip() or len(content) > 8192:
            raise ValueError("记忆内容需要 1 到 8192 字符")
        if SECRET_HINT.search(title) or SECRET_HINT.search(content):
            raise ValueError("记忆疑似包含凭据")
        with self.engine.transaction() as db:
            cursor = db.execute("INSERT INTO memory_notes(kind, title, content, created) VALUES (?, ?, ?, ?)",
                                (kind, title, content, self.engine.now()))
            return cursor.lastrowid

    def retrieve(self, query):
        if not isinstance(query, str) or not query.strip() or len(query) > 120:
            raise ValueError("关键词需要 1 到 120 字符")
        with self.engine.transaction() as db:
            rows = db.execute(
                "SELECT * FROM memory_notes WHERE instr(lower(title), lower(?)) > 0 "
                "OR instr(lower(content), lower(?)) > 0 ORDER BY id DESC LIMIT 20", (query, query)
            )
            return [{**dict(row), "content": row["content"][:400]} for row in rows]

    def export(self):
        with self.engine.transaction() as db:
            return [dict(row) for row in db.execute("SELECT * FROM memory_notes ORDER BY id")]

    def delete(self, note_id):
        with self.engine.transaction() as db:
            db.execute("PRAGMA secure_delete=ON")
            return bool(db.execute("DELETE FROM memory_notes WHERE id=?", (note_id,)).rowcount)
