import http.client
import json
import re
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.parse import urlencode

from autoagent.engine import Engine
from autoagent.web import build_server


class DashboardTest(unittest.TestCase):
    def setUp(self):
        workspace = tempfile.TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.engine = Engine(Path(workspace.name) / "dashboard.db")
        self.server = build_server(self.engine, 0)
        thread = threading.Thread(target=self.server.serve_forever)
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(self.server.shutdown)
        self.origin = f"http://127.0.0.1:{self.server.server_port}"

    def request(self, path, fields=None, **overrides):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=5)
        self.addCleanup(connection.close)
        headers = {"Origin": self.origin, "Content-Type": "application/x-www-form-urlencoded", **overrides}
        connection.request("GET" if fields is None else "POST", path,
                           None if fields is None else urlencode(fields), headers)
        response = connection.getresponse()
        return response.status, response.read().decode()

    def test_dashboard_plan_submit_and_read_result(self):
        status, home = self.request("/")
        self.assertEqual(status, 200)
        csrf = re.search('name="csrf" value="([^"]+)"', home)[1]
        status, body = self.request("/plan", dict(csrf=csrf, goal="日报", source="<script>演示</script>",
                                                   acceptance="演示"))
        self.assertEqual(status, 200)
        self.assertNotIn("<script>", body)
        workflow = {"name": "日报", "steps": [{"type": "note", "value": "完成"}]}
        status, body = self.request("/run", dict(csrf=csrf, definition=json.dumps(workflow)))
        self.assertEqual(status, 200)
        self.assertIn("执行 #1 · 成功", body)
        self.assertEqual(self.request("/run/1/step-1"), (200, '["完成"]'))

    def test_origin_host_and_csrf(self):
        self.assertEqual(self.request("/", Host="other.example")[0], 403)
        self.assertEqual(self.request("/run", {"csrf": "bad"})[0], 403)
        self.assertEqual(self.request("/run", {"csrf": "bad"}, Origin="http://other.example")[0], 403)
        self.assertEqual(self.engine.recent(), [])

    def test_authenticated_webhook_and_idempotence(self):
        import hashlib
        import hmac
        import time

        key = b"local fixture key for testing only"
        workflow = {"name": "事件", "steps": [{"type": "note", "value": "收到事件"}]}
        server = build_server(self.engine, 0, (workflow, key))
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        self.addCleanup(server.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)

        def send(timestamp, signature, body):
            with_connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
            self.addCleanup(with_connection.close)
            with_connection.request("POST", "/webhook", body, {
                "X-AutoAgent-Timestamp": timestamp, "X-AutoAgent-Signature": signature,
            })
            response = with_connection.getresponse()
            return response.status, response.read()

        now = str(int(time.time()))
        body = b'{"id":"evt-1"}'
        signature = hmac.new(key, now.encode() + b"." + body, hashlib.sha256).hexdigest()
        self.assertEqual(send(now, "bad", body)[0], 401)
        self.assertEqual(send(now, signature, b'{"id":"evt-2"}')[0], 401)
        self.assertEqual(send("1", signature, body)[0], 401)
        self.assertEqual(len(self.engine.recent()), 0)
        first = send(now, signature, body)
        self.assertEqual(first[0], 200)
        self.assertEqual(first, send(now, signature, body))
        self.assertEqual(len(self.engine.recent()), 1)
