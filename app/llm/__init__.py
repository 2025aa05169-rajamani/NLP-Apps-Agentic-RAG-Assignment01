from app.config import settings
from app.llm.base import LLM


def get_llm() -> LLM:
    if settings.llm_backend == "hf_local":
        from app.llm.hf_local import HFLocalLLM
        return HFLocalLLM(settings.llm_model)
    raise ValueError(f"Unknown LLM backend: {settings.llm_backend}")
