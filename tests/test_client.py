from __future__ import annotations

import json
import os
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List

from capdecode import (
    CapDecode,
    CapDecodeAPIError,
    CapDecodeError,
    TaskFailedError,
    TaskTimeoutError,
    proxy_fields,
    turnstile_task,
)


class MockState:
    def __init__(self) -> None:
        self.requests: List[Dict[str, Any]] = []
        self.polls_before_done = 1
        self.polls_seen = 0
        self.mode = "ok"


class Handler(BaseHTTPRequestHandler):
    state: MockState

    def log_message(self, *args: Any) -> None:
        pass

    def _send(self, status: int, body: Dict[str, Any]) -> None:
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length", "0"))
        body = json.loads(self.rfile.read(length) or b"{}")
        state = self.state
        state.requests.append(
            {
                "path": self.path,
                "body": body,
                "idempotency_key": self.headers.get("Idempotency-Key"),
            }
        )

        if self.path == "/createTask":
            if state.mode == "create_error" or body.get("clientKey") == "bad":
                self._send(
                    401 if body.get("clientKey") == "bad" else 200,
                    {
                        "errorId": 1,
                        "errorCode": "ERROR_INVALID_KEY" if body.get("clientKey") == "bad" else "ERROR_INVALID_TASK",
                        "errorDescription": "Invalid API key." if body.get("clientKey") == "bad" else "websiteKey: is required",
                    },
                )
                return
            self._send(200, {"errorId": 0, "taskId": "task-123"})
            return

        if self.path == "/getTaskResult":
            state.polls_seen += 1
            if state.mode == "task_failed":
                self._send(
                    200,
                    {
                        "errorId": 1,
                        "status": "failed",
                        "taskId": body.get("taskId"),
                        "errorCode": "ERROR_SOLVE_FAILED",
                        "errorDescription": "The solver could not finish the task.",
                    },
                )
                return
            if state.polls_seen < state.polls_before_done:
                self._send(200, {"errorId": 0, "status": "processing", "taskId": body.get("taskId")})
                return
            self._send(
                200,
                {
                    "errorId": 0,
                    "status": "completed",
                    "taskId": body.get("taskId"),
                    "cost": 0.00025,
                    "solve_ms": 1234,
                    "solution": {"value": "0.token-abc", "useragent": "Mozilla/5.0"},
                },
            )
            return

        if self.path == "/getBalance":
            if body.get("clientKey") == "bad":
                self._send(200, {"errorId": 1, "errorCode": "ERROR_INVALID_KEY", "errorDescription": "Invalid API key."})
                return
            self._send(200, {"errorId": 0, "balance": 1.25})
            return

        self._send(404, {"errorId": 1, "errorCode": "ERROR_NOT_FOUND", "errorDescription": "Not found."})


class CapDecodeClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self.state = MockState()

        handler = type("BoundHandler", (Handler,), {"state": self.state})
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        host, port = self.server.server_address
        self.base_url = f"http://{host}:{port}"
        self.client = CapDecode("cd_live_test", base_url=self.base_url)

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()

    def test_missing_key_raises(self) -> None:
        old = os.environ.pop("CAPDECODE_API_KEY", None)
        try:
            with self.assertRaises(CapDecodeError):
                CapDecode()
        finally:
            if old is not None:
                os.environ["CAPDECODE_API_KEY"] = old

    def test_env_key_is_used(self) -> None:
        old = os.environ.get("CAPDECODE_API_KEY")
        os.environ["CAPDECODE_API_KEY"] = "from-env"
        try:
            self.assertEqual(CapDecode(base_url=self.base_url).api_key, "from-env")
        finally:
            if old is None:
                os.environ.pop("CAPDECODE_API_KEY", None)
            else:
                os.environ["CAPDECODE_API_KEY"] = old

    def test_solve_turnstile_creates_polls_and_returns_token(self) -> None:
        token = self.client.solve_turnstile(
            "https://example.com/login",
            "0x4AAAAAAABkMYinukE8nzY",
            action="login",
            cdata="ctx",
            useragent="Mozilla/5.0 Test",
            poll_interval=0.01,
        )
        self.assertEqual(token, "0.token-abc")
        create = self.state.requests[0]
        self.assertEqual(create["path"], "/createTask")
        self.assertEqual(create["body"]["clientKey"], "cd_live_test")
        self.assertEqual(
            create["body"]["task"],
            {
                "type": "turnstile",
                "websiteURL": "https://example.com/login",
                "websiteKey": "0x4AAAAAAABkMYinukE8nzY",
                "action": "login",
                "cdata": "ctx",
                "useragent": "Mozilla/5.0 Test",
            },
        )
        self.assertEqual(self.state.requests[1]["path"], "/getTaskResult")
        self.assertEqual(self.state.requests[1]["body"]["taskId"], "task-123")

    def test_idempotency_key_header_is_sent(self) -> None:
        self.client.create_task({"type": "turnstile"}, idempotency_key="order-42")
        self.assertEqual(self.state.requests[0]["idempotency_key"], "order-42")

    def test_wait_result_handles_processing_then_completed(self) -> None:
        self.state.polls_before_done = 3
        result = self.client.solve(
            {"type": "turnstile", "websiteURL": "https://example.com", "websiteKey": "0x4"},
            poll_interval=0.005,
        )
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["solution"]["value"], "0.token-abc")
        self.assertEqual(self.state.polls_seen, 3)

    def test_invalid_key_raises_api_error(self) -> None:
        bad = CapDecode("bad", base_url=self.base_url)
        with self.assertRaises(CapDecodeAPIError) as ctx:
            bad.solve_turnstile("https://example.com", "0x4", poll_interval=0.01)
        self.assertEqual(ctx.exception.error_code, "ERROR_INVALID_KEY")

    def test_create_error_raises_api_error(self) -> None:
        self.state.mode = "create_error"
        with self.assertRaises(CapDecodeAPIError) as ctx:
            self.client.create_task({"type": "turnstile"})
        self.assertEqual(ctx.exception.error_code, "ERROR_INVALID_TASK")
        self.assertIn("websiteKey", str(ctx.exception))

    def test_failed_task_raises_task_failed_error(self) -> None:
        self.state.mode = "task_failed"
        with self.assertRaises(TaskFailedError) as ctx:
            self.client.solve_turnstile("https://example.com", "0x4", poll_interval=0.01)
        self.assertEqual(ctx.exception.task_id, "task-123")
        self.assertEqual(ctx.exception.error_code, "ERROR_SOLVE_FAILED")

    def test_timeout_raises_task_timeout_error(self) -> None:
        self.state.polls_before_done = 99
        with self.assertRaises(TaskTimeoutError):
            self.client.solve_turnstile("https://example.com", "0x4", timeout=0.02, poll_interval=0.005)

    def test_get_balance(self) -> None:
        self.assertEqual(self.client.get_balance(), 1.25)

    def test_unreachable_base_url_raises_client_error(self) -> None:
        client = CapDecode("cd_live_test", base_url="http://127.0.0.1:1", timeout=1)
        with self.assertRaises(CapDecodeError):
            client.get_balance()


class HelperTests(unittest.TestCase):
    def test_turnstile_task_omits_empty_optionals(self) -> None:
        self.assertEqual(
            turnstile_task("https://example.com", "0x4"),
            {"type": "turnstile", "websiteURL": "https://example.com", "websiteKey": "0x4"},
        )

    def test_proxy_url_is_parsed(self) -> None:
        self.assertEqual(
            proxy_fields("http://user:p%40ss@203.0.113.10:8080"),
            {
                "proxyType": "http",
                "proxyAddress": "203.0.113.10",
                "proxyPort": "8080",
                "proxyLogin": "user",
                "proxyPassword": "p@ss",
            },
        )

    def test_proxy_dict_gets_default_type(self) -> None:
        self.assertEqual(
            proxy_fields({"proxyAddress": "203.0.113.10", "proxyPort": 8080}),
            {"proxyAddress": "203.0.113.10", "proxyPort": 8080, "proxyType": "http"},
        )

    def test_invalid_proxy_raises(self) -> None:
        with self.assertRaises(ValueError):
            proxy_fields("not-a-proxy")


if __name__ == "__main__":
    unittest.main()
