from langchain.tools import ToolRuntime, tool
from pydantic import BaseModel, Field

from app.constants import SEARCH_QUERY_MAX_LENGTH, SEARCH_QUERY_MIN_LENGTH
from app.tools.context import ToolContext
from app.utils import rag


class SearchPolicies(BaseModel):
    query: str = Field(
        min_length=SEARCH_QUERY_MIN_LENGTH,
        max_length=SEARCH_QUERY_MAX_LENGTH,
        description="A complete, standalone search query, e.g. 'sick leave entitlement per year'. "
        "Resolve follow-ups using the conversation (not just 'and for sick leave?').",
    )


@tool(args_schema=SearchPolicies)
async def search_policies(query: str, runtime: ToolRuntime[ToolContext]) -> str:
    """Search the company's HR policy documents. Use it for any question about policies,
    benefits, leave rules, conduct, IT or other workplace topics before answering."""
    ctx = runtime.context
    chunks = await rag.retrieve(query, ctx.user.role.name)
    if not chunks:
        return "No matching policy excerpts found."
    context, id_map = rag.build_context_for(chunks, start=len(ctx.chunks))
    ctx.chunks += chunks  # kept for the sources once the answer is done
    ctx.id_map |= id_map
    return f"{context}\n\n(Add the [cN.sN] tag right after each fact you use from these lines.)"
