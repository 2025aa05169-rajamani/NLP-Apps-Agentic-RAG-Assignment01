from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_backend: str = "hf_local"
    llm_model: str = "Qwen/Qwen2.5-1.5B-Instruct"
    embed_model: str = "BAAI/bge-small-en-v1.5"
    chroma_dir: str = "data/chroma"
    trace_dir: str = "data/traces"
    max_iterations: int = 6
    top_k: int = 4
    sim_threshold: float = 0.35
    tool_timeout_s: int = 30
    context_budget_chars: int = 12000
    obs_chunk_chars: int = 1000  # characters of each retrieved chunk shown to the LLM
    parse_retries: int = 1
    llm_4bit: bool = False
    openai_base_url: str = "http://localhost:8001/v1"
    openai_api_key: str = "EMPTY"
    enable_multi_agent: bool = False
    api_url: str = "http://localhost:8000"


settings = Settings()
