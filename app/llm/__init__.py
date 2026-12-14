from app.config import settings
from app.llm.base import LLM


def get_llm() -> LLM:
    if settings.llm_backend == "hf_local":
        from app.llm.hf_local import HFLocalLLM
        return HFLocalLLM(settings.llm_model, load_4bit=settings.llm_4bit)
    if settings.llm_backend == "openai_compat":
        from app.llm.openai_compat import OpenAICompatLLM
        return OpenAICompatLLM(settings.llm_model)
    raise ValueError(f"Unknown LLM backend: {settings.llm_backend}")
