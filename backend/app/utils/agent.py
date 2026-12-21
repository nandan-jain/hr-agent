"""The chat agent: the LLM plus the tools it may call (LangChain's create_agent)."""

from functools import lru_cache

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware
from langchain_core.messages import AIMessage, ToolMessage

from app.constants import MODEL_CALL_LIMIT, SEARCH_HISTORY_OUTPUT, SEARCH_TOOL, TOOL_CALL_LIMIT
from app.tools import TOOLS, ToolContext
from app.utils import rag


def collect_tool_calls(update: dict, calls: list[dict]) -> None:
    """Add the tool calls and their outputs from one agent step ("updates" stream) to `calls`.

    Saved with the answer as [{id, name, args, output}] and replayed with the history.
    """
    for step in update.values():
        for msg in (step or {}).get("messages", []):
            if isinstance(msg, AIMessage):
                calls += [
                    {"id": c["id"], "name": c["name"], "args": c["args"], "output": ""}
                    for c in msg.tool_calls
                ]
            elif isinstance(msg, ToolMessage):
                output = SEARCH_HISTORY_OUTPUT if msg.name == SEARCH_TOOL else msg.text
                for call in calls:
                    if call["id"] == msg.tool_call_id:
                        call["output"] = output


@lru_cache
def chat_agent():
    return create_agent(
        rag.chat_model(),
        TOOLS,
        context_schema=ToolContext,
        middleware=[
            ToolCallLimitMiddleware(run_limit=TOOL_CALL_LIMIT),
            ModelCallLimitMiddleware(run_limit=MODEL_CALL_LIMIT),
        ],
    )
