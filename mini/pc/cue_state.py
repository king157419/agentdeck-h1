"""Cue Mini 的状态模型和本机中枢适配。"""

from dataclasses import dataclass
import json
from pathlib import Path, PureWindowsPath
import time

HUB_URL = "http://127.0.0.1:47800/state"
VARIANTS = json.loads(Path(__file__).resolve().parents[1].joinpath("variants.json").read_text(encoding="utf-8"))
AGENTS = {"cc": "claude", "cx": "codex", "ds": "deepseek",
          "claude": "claude", "codex": "codex", "deepseek": "deepseek"}
STATUSES = {"think": "RUN", "tool": "RUN", "wait": "ASK", "locked": "ASK",
            "done": "DONE", "error": "ERR", "idle": "IDLE"}


@dataclass(frozen=True)
class Session:
    id: str
    agent: str
    title: str
    project: str
    status: str
    tool: str = ""
    detail: str = ""
    elapsed: float = 0
    focused: bool = False


@dataclass(frozen=True)
class Pending:
    session_id: str
    command: str
    risk: str
    tool: str = ""


@dataclass(frozen=True)
class State:
    sessions: tuple[Session, ...] = ()
    pending: Pending | None = None


def _session_id(record):
    return f'{record.get("agent", "")}:{record["session_id"]}'


def from_hub_state(payload, *, now=None):
    """读取 /state 快照，按 slot 标出中枢选中的会话。"""
    if isinstance(payload, (str, bytes, bytearray)):
        payload = json.loads(payload)
    now = time.time() if now is None else now
    sessions = []
    for item in payload["sessions"]:
        status = STATUSES.get(item.get("state"), "IDLE")
        tool, _, detail = (item.get("activity") or "").partition(" ")
        project = PureWindowsPath(item.get("cwd") or "").name or item.get("project") or item.get("name") or ""
        # 中枢提供最后更新时间，用它估算当前活动已持续的时间。
        updated = item.get("last_updated")
        elapsed = max(0, now - updated) if isinstance(updated, (int, float)) else 0
        sessions.append(Session(
            _session_id(item), AGENTS.get(item.get("agent"), "other"),
            item.get("title") or item.get("name") or project or "Agent", project, status,
            tool=tool if status == "RUN" else "",
            detail=item.get("label") or (detail if status == "RUN" else ""),
            elapsed=elapsed, focused=item.get("slot") == payload.get("selected_slot")
            and item.get("slot") is not None,
        ))
    requests = payload.get("pending") or []
    request = next(
        (item for item in requests if item["id"] == payload.get("displayed_request_id")),
        requests[0] if requests else None,
    )
    pending = None
    if request is not None:
        # 命令原文只用来归类成大致状态（cue_brief），不会原样画到屏上。
        pending = Pending(_session_id(request), request.get("command") or request.get("summary") or "",
                          "LOW" if request.get("risk") == "low" else "HIGH", request.get("tool_name") or "")
    return State(tuple(sessions), pending)
