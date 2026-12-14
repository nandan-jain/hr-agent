"""The chat agent: the LLM plus the tools it may call (LangChain's create_agent)."""

from functools import lru_cache

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware

from app.constants import MODEL_CALL_LIMIT, TOOL_CALL_LIMIT
from app.tools import TOOLS, ToolContext
from app.utils import rag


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
