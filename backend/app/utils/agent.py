"""The chat agent: the LLM plus the tools it may call (LangChain's create_agent)."""

from functools import lru_cache

from langchain.agents import create_agent
from langchain.agents.middleware import ModelCallLimitMiddleware, ToolCallLimitMiddleware

from app.tools import TOOLS, ToolContext
from app.utils import rag


@lru_cache
def chat_agent():
    return create_agent(
        rag.chat_model(),
        TOOLS,
        context_schema=ToolContext,
        middleware=[
            # after 3 tool calls further ones are refused, so the model answers with what it has
            ToolCallLimitMiddleware(run_limit=3),
            ModelCallLimitMiddleware(run_limit=5),  # hard stop
        ],
    )
