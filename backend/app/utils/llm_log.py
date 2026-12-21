"""Writes every request sent to the LLM and its response to LLM_LOG_FILE, for debugging.

One question can take several calls: the model asks for a tool, then answers from its result.
"""

import json
import logging
import time
from functools import lru_cache
from logging.handlers import RotatingFileHandler
from pathlib import Path
from uuid import UUID

from langchain_core.callbacks import BaseCallbackHandler
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage
from langchain_core.outputs import LLMResult

from app.config import settings
from app.constants import LLM_LOG_BACKUPS, LLM_LOG_MAX_BYTES


@lru_cache
def _logger() -> logging.Logger:
    path = Path(settings.llm_log_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        path, maxBytes=LLM_LOG_MAX_BYTES, backupCount=LLM_LOG_BACKUPS, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s\n"))
    logger = logging.getLogger("app.llm")
    logger.setLevel(logging.INFO)
    logger.propagate = False  # only to the file, not the console
    logger.addHandler(handler)
    return logger


def _tool_calls(message: BaseMessage) -> list[str]:
    calls = getattr(message, "tool_calls", []) + getattr(message, "invalid_tool_calls", [])
    return [
        f"-> calls {c['name']}({json.dumps(c['args'], ensure_ascii=False, default=str)})"
        for c in calls
    ]


def _format(message: BaseMessage) -> str:
    name = f" {message.name}" if isinstance(message, ToolMessage) and message.name else ""
    return "\n".join([f"[{message.type}{name}]", *filter(None, [message.text]), *_tool_calls(message)])


class LLMLogger(BaseCallbackHandler):
    def __init__(self) -> None:
        self._started: dict[UUID, tuple[str, float]] = {}  # run id -> (label, start time)

    def on_chat_model_start(self, serialized, messages, *, run_id, metadata=None, **kwargs) -> None:
        sent = messages[0]
        last = max((i for i, m in enumerate(sent) if isinstance(m, HumanMessage)), default=0)
        question = sent[last].text
        call = 1 + sum(isinstance(m, AIMessage) for m in sent[last:])
        label = f"chat={(metadata or {}).get('chat_id', '-')} call={call} id={run_id.hex[-6:]}"
        self._started[run_id] = (label, time.monotonic())

        params = kwargs.get("invocation_params", {})
        tools = [json.dumps(t, ensure_ascii=False) for t in params.get("tools", [])]
        _logger().info(
            "===== REQUEST %s =====\nquestion: %s\nmodel: %s\n\n--- messages ---\n%s\n\n"
            "--- tools ---\n%s",
            label,
            question,
            params.get("model"),
            "\n\n".join(_format(m) for m in sent),
            "\n".join(tools) or "none",
        )

    def on_llm_end(self, response: LLMResult, *, run_id, **kwargs) -> None:
        label, started = self._started.pop(run_id, ("", time.monotonic()))
        message = response.generations[0][0].message
        _logger().info(
            "===== RESPONSE %s (%.1fs) =====\n%s", label, time.monotonic() - started, _format(message)
        )

    def on_llm_error(self, error: BaseException, *, run_id, **kwargs) -> None:
        label, started = self._started.pop(run_id, ("", time.monotonic()))
        _logger().info(
            "===== ERROR %s (%.1fs) =====\n%r", label, time.monotonic() - started, error
        )
