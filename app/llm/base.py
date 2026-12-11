from abc import ABC, abstractmethod


class LLM(ABC):
    @abstractmethod
    def generate(self, messages: list[dict], max_new_tokens: int = 512,
                 temperature: float = 0.1) -> str:
        """messages: [{'role': 'system'|'user'|'assistant', 'content': str}]"""
