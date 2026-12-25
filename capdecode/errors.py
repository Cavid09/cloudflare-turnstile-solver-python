from __future__ import annotations

from typing import Any, Dict, Optional


class CapDecodeError(Exception):
    pass


class CapDecodeAPIError(CapDecodeError):
    def __init__(
        self,
        error_code: str,
        error_description: str,
        *,
        error_id: Optional[int] = None,
        response: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.error_code = error_code
        self.error_description = error_description
        self.error_id = error_id
        self.response = response or {}
        super().__init__(f"{error_code}: {error_description}")


class TaskFailedError(CapDecodeError):
    def __init__(self, task_id: str, response: Dict[str, Any]) -> None:
        self.task_id = task_id
        self.response = response
        self.error_code = str(response.get("errorCode") or "TASK_FAILED")
        self.error_description = str(
            response.get("errorDescription") or "The task failed. Its price was refunded."
        )
        super().__init__(f"{self.error_code}: {self.error_description}")


class TaskTimeoutError(CapDecodeError):
    def __init__(self, task_id: str, timeout: float) -> None:
        self.task_id = task_id
        self.timeout = timeout
        super().__init__(
            f"Task {task_id} did not finish within {timeout:g} seconds. "
            "Keep polling get_task_result() with the same task id; the task is not lost."
        )
