"""Optional OpenAI-compatible backend (vLLM, Ollama, LM Studio...). Owner: Dev B."""
import requests

from app.config import settings
from app.llm.base import LLM


class OpenAICompatLLM(LLM):
    def __init__(self, model_name: str, base_url: str | None = None, api_key: str | None = None):
        self.model = model_name
        self.url = (base_url or settings.openai_base_url).rstrip("/") + "/chat/completions"
        token = api_key or settings.openai_api_key
        self.headers = {"Authorization": f"Bearer {token}"}

    def generate(self, messages, max_new_tokens=512, temperature=0.1) -> str:
        r = requests.post(self.url, headers=self.headers, timeout=120, json={
            "model": self.model, "messages": messages,
            "max_tokens": max_new_tokens, "temperature": temperature})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
