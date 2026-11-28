"""Portable contract for optional real-browser host runtimes.

This module does not launch Docker, Chrome, CDP, or noVNC.  It normalizes the
boundary a host such as Agent Browser Runtime can implement without making a
browser runtime a MakeCrew dependency.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable


class BrowserRuntimeError(ValueError):
    """Raised when a browser lease or evidence response breaks its contract."""


AcquireLease = Callable[[dict[str, Any]], dict[str, Any]]
BrowserAction = Callable[[str, str, dict[str, Any]], dict[str, Any]]
ReleaseLease = Callable[[str], dict[str, Any]]
StatusProbe = Callable[[], dict[str, Any]]


@dataclass(frozen=True)
class BrowserLease:
    lease_id: str
    agent_id: str
    task_id: str
    domain: str
    tab_id: str = ""
    status: str = "allocated"
    mode: str = "shared-context-tab-group"


def _text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BrowserRuntimeError(f"浏览器回执缺少 {field}")
    return value.strip()


class BrowserRuntimeAdapter:
    """Adapter for lease-scoped browser work and evidence capture.

    Hosts should implement callbacks using their own broker/runtime.  Every
    browser action returns an evidence-bearing JSON object; the adapter never
    treats a planned navigation as completed work.
    """

    def __init__(
        self,
        *,
        acquire_lease: AcquireLease | None = None,
        browser_action: BrowserAction | None = None,
        release_lease: ReleaseLease | None = None,
        status_probe: StatusProbe | None = None,
    ) -> None:
        self.acquire_lease = acquire_lease
        self.browser_action = browser_action
        self.release_lease = release_lease
        self.status_probe = status_probe

    def acquire(self, *, agent_id: str, task_id: str, domain: str, mode: str = "shared-context-tab-group") -> BrowserLease:
        if self.acquire_lease is None:
            raise BrowserRuntimeError("宿主未提供 acquire_lease 回调")
        request = {"agentId": _text(agent_id, "agentId"), "taskId": _text(task_id, "taskId"),
                   "domain": _text(domain, "domain"), "mode": _text(mode, "mode")}
        response = self.acquire_lease(request)
        if not isinstance(response, dict):
            raise BrowserRuntimeError("acquire_lease 必须返回 JSON 对象")
        return BrowserLease(
            lease_id=_text(response.get("leaseId", response.get("id")), "leaseId"),
            agent_id=request["agentId"], task_id=request["taskId"], domain=request["domain"],
            tab_id=str(response.get("tabId", "")).strip(),
            status=str(response.get("status", "allocated")).strip() or "allocated",
            mode=str(response.get("mode", mode)).strip() or mode,
        )

    def act(self, lease: BrowserLease, action: str, **params: Any) -> dict[str, Any]:
        if self.browser_action is None:
            raise BrowserRuntimeError("宿主未提供 browser_action 回调")
        result = self.browser_action(lease.lease_id, _text(action, "action"), dict(params))
        if not isinstance(result, dict):
            raise BrowserRuntimeError("browser_action 必须返回 JSON 对象")
        status = str(result.get("status", "")).strip().lower()
        if status in {"planned", "queued"}:
            raise BrowserRuntimeError("浏览器动作尚未执行，不能作为完成证据")
        if status in {"failed", "error", "blocked"}:
            return result
        if status not in {"ok", "completed", "accepted"}:
            raise BrowserRuntimeError("browser_action.status 缺少有效执行状态")
        return result

    def release(self, lease: BrowserLease) -> dict[str, Any]:
        if self.release_lease is None:
            raise BrowserRuntimeError("宿主未提供 release_lease 回调")
        result = self.release_lease(lease.lease_id)
        if not isinstance(result, dict):
            raise BrowserRuntimeError("release_lease 必须返回 JSON 对象")
        return result

    def status(self) -> dict[str, Any]:
        if self.status_probe is None:
            return {"status": "not_configured"}
        result = self.status_probe()
        if not isinstance(result, dict):
            raise BrowserRuntimeError("status_probe 必须返回 JSON 对象")
        return result


__all__ = ["BrowserLease", "BrowserRuntimeAdapter", "BrowserRuntimeError"]
