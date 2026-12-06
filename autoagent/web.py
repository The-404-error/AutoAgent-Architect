"""Loopback-only dashboard for the local workflow engine."""

import hashlib
import hmac
import html
import json
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

from .engine import encode, validate
from .planner import plan


CSS = """
:root{font-family:system-ui,sans-serif;color:#223129;background:#f6f7f3}
body{margin:0}header{background:#17382e;color:white;padding:1.25rem max(6vw,1rem)}
main{width:min(68rem,90vw);margin:2rem auto;display:grid;gap:1.25rem}
.workbench{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:1.25rem}
section{background:white;border:1px solid #dce6dd;border-radius:1rem;padding:1.25rem}
h1,h2{margin:0 0 1rem}label{display:block;margin:.75rem 0}
input,textarea{box-sizing:border-box;width:100%;margin-top:.25rem;padding:.65rem;
border:1px solid #a8bbae;border-radius:.5rem;font:inherit}
textarea{min-height:8rem}button{border:0;border-radius:.5rem;padding:.6rem .9rem;
background:#19654d;color:white;cursor:pointer;font:inherit}
pre{white-space:pre-wrap;overflow-wrap:anywhere;background:#edf4ef;padding:.75rem}
a{color:#125841}ul{padding-left:1.25rem}li{padding:.25rem}
.controls{display:flex;gap:.5rem;flex-wrap:wrap}
@media(max-width:720px){.workbench{grid-template-columns:1fr}}
"""
STATUS = {"ok": "成功", "failed": "失败", "paused": "已暂停", "running": "进行中",
          "queued": "待运行", "skipped": "已跳过"}


def escape(text):
    return html.escape(str(text), quote=True)


def build_server(engine, port, webhook=None):
    if webhook is not None:
        workflow, key = webhook
        workflow = validate(workflow)
        if len(key) < 32:
            raise ValueError("Webhook 密钥至少需要 32 字节")
    token = secrets.token_urlsafe(32)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            # URLs and form payloads may contain workflow identifiers or data.
            return

        def respond(self, status, value, content_type="text/html; charset=utf-8"):
            data = value.encode()
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'self'; form-action 'self'; "
                             "frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(data)

        def local(self):
            port = self.server.server_port
            return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

        def page(self, message="", definition="", run=None, skill="", status=200):
            csrf = f'<input type="hidden" name="csrf" value="{token}">'
            runs = "".join(
                f'<li><a href="/run/{item["id"]}">{escape(item["name"])}</a> · {STATUS[item["status"]]}</li>'
                for item in engine.recent()
            ) or "<li>尚无执行记录</li>"
            detail = ""
            if run:
                run_id = run["id"]
                steps = "".join(
                    f'<li>{escape(step["step_id"])} · {STATUS[step["status"]]} · {step["attempts"]} 次 '
                    f'<a href="/run/{run_id}/{escape(step["step_id"])}">查看结果</a></li>'
                    for step in run["steps"]
                )
                detail = f"""
                <section><h2>执行 #{run_id} · {STATUS[run["status"]]}</h2><ul>{steps}</ul>
                <div class="controls"><form method="post" action="/pause/{run_id}">{csrf}
                <button>暂停</button></form><form method="post" action="/resume/{run_id}">{csrf}
                <button>继续执行</button></form></div></section>"""
            banner = f'<p role="status">{escape(message)}</p>' if message else ""
            skill_block = f"<section><h2>SKILL.md</h2><pre>{escape(skill)}</pre></section>" if skill else ""
            self.respond(status, f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>AutoAgent Architect</title><link rel="stylesheet" href="/style.css">
            <header><h1>AutoAgent Architect</h1>本地自动化管理</header><main>{banner}
            <div class="workbench"><section><h2>生成报告工作流</h2>
            <form method="post" action="/plan">{csrf}
            <label>任务目标<input name="goal" maxlength="120" placeholder="例如：整理每日工作记录"></label>
            <label>输入文本（每条独立成行）<textarea name="source" maxlength="8192"></textarea></label>
            <label>过滤关键词（选填）<input name="keyword"></label>
            <label>结果必含文本<input name="acceptance"></label>
            <button>生成工作流</button></form></section>
            <section><h2>编辑并运行</h2><form method="post" action="/run">{csrf}
            <label>工作流 JSON<textarea name="definition" required spellcheck="false">{escape(definition)}</textarea></label>
            <button>运行工作流</button></form></section></div>
            {skill_block}{detail}<section><h2>最近运行</h2><ul>{runs}</ul></section></main></html>""")

        def do_GET(self):
            if not self.local():
                self.respond(403, "仅限本机访问")
                return
            parts = urlsplit(self.path).path.strip("/").split("/")
            try:
                if parts == [""]:
                    self.page()
                elif parts == ["style.css"]:
                    self.respond(200, CSS, "text/css; charset=utf-8")
                elif parts[0] == "run" and len(parts) in (2, 3):
                    run = engine.get(int(parts[1]))
                    if len(parts) == 3:
                        self.respond(200, encode(engine.output(run["id"], parts[2])), "application/json")
                    else:
                        self.page(run=run)
                else:
                    self.respond(404, "页面不存在")
            except ValueError:
                self.respond(404, "记录不存在")

        def receive_webhook(self):
            if webhook is None:
                self.respond(404, "页面不存在")
                return
            if not self.local() or self.headers.get("Origin") is not None:
                self.respond(403, "来源无效")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                timestamp = self.headers.get("X-AutoAgent-Timestamp", "")
                if not 1 <= length <= 4096 or len(timestamp) > 12 or abs(time.time() - int(timestamp)) > 300:
                    self.respond(401, "Webhook 凭据无效")
                    return
                self.connection.settimeout(5)
                body = self.rfile.read(length)
                signature = hmac.new(key, timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
                supplied = self.headers.get("X-AutoAgent-Signature", "").encode()
                if not hmac.compare_digest(signature.encode(), supplied):
                    self.respond(401, "Webhook 凭据无效")
                    return
                event = json.loads(body)
                if not isinstance(event, dict) or set(event) != {"id"} or not isinstance(event["id"], str):
                    raise ValueError("事件仅接受 ID")
                if not 1 <= len(event["id"]) <= 120:
                    raise ValueError("事件 ID 长度无效")
                event_hash = hashlib.sha256(event["id"].encode()).hexdigest()
                run_id = engine.submit(workflow, f"webhook:{event_hash}")
                self.respond(200, encode(engine.run(run_id)), "application/json")
            except (ValueError, UnicodeError, TimeoutError):
                self.respond(400, "Webhook 请求无效")

        def do_POST(self):
            if self.path == "/webhook":
                self.receive_webhook()
                return
            expected_origin = f"http://{self.headers.get('Host')}"
            if not self.local() or self.headers.get("Origin") != expected_origin:
                self.respond(403, "来源无效")
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 1 <= length <= 131072:
                    self.respond(413, "表单大小超限")
                    return
                if self.headers.get_content_type() != "application/x-www-form-urlencoded":
                    self.respond(415, "表单类型无效")
                    return
                self.connection.settimeout(5)
                fields = parse_qs(self.rfile.read(length).decode(), max_num_fields=10)
                if not secrets.compare_digest(fields.get("csrf", [""])[0].encode(), token.encode()):
                    self.respond(403, "表单凭据无效")
                    return
                parts = urlsplit(self.path).path.strip("/").split("/")
                if parts == ["plan"]:
                    result = plan(*(fields.get(field, [""])[0]
                                    for field in ("goal", "source", "keyword", "acceptance")))
                    if "questions" in result:
                        self.page(message=" ".join(result["questions"]), status=422)
                    else:
                        self.page(definition=json.dumps(result["workflow"], ensure_ascii=False, indent=2),
                                  skill=result["skill"])
                elif parts == ["run"]:
                    definition = fields.get("definition", [""])[0]
                    run_id = engine.submit(json.loads(definition), f"ui:{uuid4()}")
                    self.page(definition=definition, run=engine.run(run_id))
                elif len(parts) == 2 and parts[0] in ("pause", "resume"):
                    run_id = int(parts[1])
                    if parts[0] == "pause":
                        engine.pause(run_id)
                        self.page(run=engine.get(run_id))
                    else:
                        self.page(run=engine.resume(run_id))
                else:
                    self.respond(404, "页面不存在")
            except (ValueError, UnicodeError, TimeoutError):
                self.page(message="请求无法处理，请检查输入。", status=400)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def start(engine, port, webhook=None):
    with build_server(engine, port, webhook) as server:
        print(f"AutoAgent Architect · http://127.0.0.1:{server.server_port}", flush=True)
        server.serve_forever()
