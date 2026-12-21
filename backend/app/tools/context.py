from dataclasses import dataclass, field

from langchain_core.documents import Document as LCDocument

from app.models import User


@dataclass
class ToolContext:
    """What tools share during one answer: who is asking, and the passages found (for sources)."""

    user: User
    chunks: list[LCDocument] = field(default_factory=list)
    id_map: dict[str, dict] = field(default_factory=dict)
