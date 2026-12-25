from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, Mapping, Optional, Union

from .errors import CapDecodeAPIError, CapDecodeError, TaskFailedError, TaskTimeoutError

__all__ = [
    "CapDecode",
    "DEFAULT_BASE_URL",
    "CapDecodeError",
    "CapDecodeAPIError",
    "TaskFailedError",
    "TaskTimeoutError",
    "turnstile_task",
    "proxy_fields",
]

VERSION = "0.1.0"
DEFAULT_BASE_URL = "https://capdecode.net"
DEFAULT_POLL_INTERVAL = 2.0
DEFAULT_SOLVE_TIMEOUT = 300.0

ProxyLike = Union[str, Mapping[str, Any], None]


def proxy_fields(proxy: ProxyLike) -> Dict[str, Any]:
    if proxy is None:
        return {}
    if isinstance(proxy, Mapping):
        fields = dict(proxy)
        if "proxyAddress" not in fields or "proxyPort" not in fields:
            raise ValueError("proxy dict needs proxyAddress and proxyPort")
        fields.setdefault("proxyType", "http")
        return fields

    raw = str(proxy).strip()
    if not raw:
        return {}
    parsed = urllib.parse.urlsplit(raw if "://" in raw else f"http://{raw}")
    if not parsed.hostname or not parsed.port:
        raise ValueError(f"Invalid proxy {proxy!r}: expected http://user:pass@host:port")
    fields: Dict[str, Any] = {
        "proxyType": "http",
        "proxyAddress": parsed.hostname,
        "proxyPort": str(parsed.port),
    }
    if parsed.username:
        fields["proxyLogin"] = urllib.parse.unquote(parsed.username)
    if parsed.password:
        fields["proxyPassword"] = urllib.parse.unquote(parsed.password)
    return fields


def turnstile_task(
    website_url: str,
    website_key: str,
    *,
    action: Optional[str] = None,
    cdata: Optional[str] = None,
    useragent: Optional[str] = None,
    proxy: ProxyLike = None,
) -> Dict[str, Any]:
    task: Dict[str, Any] = {
        "type": "turnstile",
        "websiteURL": website_url,
        "websiteKey": website_key,
    }
    if action:
        task["action"] = action
    if cdata:
        task["cdata"] = cdata
    if useragent:
        task["useragent"] = useragent
    task.update(proxy_fields(proxy))
    return task


class CapDecode:
    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: float = 30.0,
    ) -> None:
        key = api_key or os.environ.get("CAPDECODE_API_KEY")
        if not key:
            raise CapDecodeError(
                "Missing API key. Pass api_key=... or set the CAPDECODE_API_KEY "
                "environment variable. Get a key at https://capdecode.net/register"
            )
        self.api_key = key
        self.base_url = (
            base_url
            or os.environ.get("CAPDECODE_BASE_URL")
            or DEFAULT_BASE_URL
        ).rstrip("/")
        self.timeout = timeout

    def _post(
        self,
        path: str,
        payload: Mapping[str, Any],
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": f"capdecode-python/{VERSION}",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key
        request = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except urllib.error.HTTPError as exc:
            raw = exc.read()
            exc.close()
            try:
                data = json.loads(raw)
            except ValueError:
                raise CapDecodeError(
                    f"HTTP {exc.code} from {url}: {raw[:200].decode('utf-8', 'replace')}"
                ) from exc
            if isinstance(data, dict):
                return data
            raise CapDecodeError(f"HTTP {exc.code} from {url}") from exc
        except urllib.error.URLError as exc:
            raise CapDecodeError(f"Cannot reach CapDecode at {self.base_url}: {exc.reason}") from exc
        except TimeoutError as exc:
            raise CapDecodeError(f"Request to {url} timed out after {self.timeout:g}s") from exc

        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise CapDecodeError(f"Non-JSON response from {url}: {raw[:200]!r}") from exc
        if not isinstance(data, dict):
            raise CapDecodeError(f"Unexpected response from {url}: {data!r}")
        return data

    @staticmethod
    def _api_error(data: Mapping[str, Any]) -> CapDecodeAPIError:
        return CapDecodeAPIError(
            str(data.get("errorCode") or "UNKNOWN_ERROR"),
            str(data.get("errorDescription") or "CapDecode API returned an error."),
            error_id=data.get("errorId"),
            response=dict(data),
        )

    def create_task(
        self,
        task: Mapping[str, Any],
        *,
        idempotency_key: Optional[str] = None,
    ) -> str:
        data = self._post(
            "/createTask",
            {"clientKey": self.api_key, "task": dict(task)},
            idempotency_key=idempotency_key,
        )
        if data.get("errorId") != 0 or not data.get("taskId"):
            raise self._api_error(data)
        return str(data["taskId"])

    def get_task_result(self, task_id: str) -> Dict[str, Any]:
        data = self._post(
            "/getTaskResult",
            {"clientKey": self.api_key, "taskId": task_id},
        )
        if data.get("status") == "failed":
            raise TaskFailedError(task_id, data)
        if data.get("errorId") != 0:
            raise self._api_error(data)
        return data

    def wait_result(
        self,
        task_id: str,
        *,
        timeout: float = DEFAULT_SOLVE_TIMEOUT,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
    ) -> Dict[str, Any]:
        deadline = time.monotonic() + timeout
        while True:
            result = self.get_task_result(task_id)
            if result.get("status") == "completed":
                return result
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TaskTimeoutError(task_id, timeout)
            time.sleep(min(poll_interval, remaining))

    def solve(
        self,
        task: Mapping[str, Any],
        *,
        idempotency_key: Optional[str] = None,
        timeout: float = DEFAULT_SOLVE_TIMEOUT,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
    ) -> Dict[str, Any]:
        task_id = self.create_task(task, idempotency_key=idempotency_key)
        return self.wait_result(task_id, timeout=timeout, poll_interval=poll_interval)

    def solve_turnstile(
        self,
        website_url: str,
        website_key: str,
        *,
        action: Optional[str] = None,
        cdata: Optional[str] = None,
        useragent: Optional[str] = None,
        proxy: ProxyLike = None,
        timeout: float = DEFAULT_SOLVE_TIMEOUT,
        poll_interval: float = DEFAULT_POLL_INTERVAL,
        idempotency_key: Optional[str] = None,
    ) -> str:
        task = turnstile_task(
            website_url,
            website_key,
            action=action,
            cdata=cdata,
            useragent=useragent,
            proxy=proxy,
        )
        result = self.solve(
            task,
            idempotency_key=idempotency_key,
            timeout=timeout,
            poll_interval=poll_interval,
        )
        solution = result.get("solution") or {}
        token = solution.get("value")
        if not token:
            raise CapDecodeError(f"Task completed without solution.value: {result!r}")
        return str(token)

    def get_balance(self) -> float:
        data = self._post("/getBalance", {"clientKey": self.api_key})
        if data.get("errorId") != 0:
            raise self._api_error(data)
        return float(data.get("balance", 0.0))
