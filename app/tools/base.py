from abc import ABC, abstractmethod

from app.schemas import ToolResult


class Tool(ABC):
    name: str
    description: str  # shown to the LLM, include input schema

    @abstractmethod
    def run(self, **kwargs) -> ToolResult: ...
