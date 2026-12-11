from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_backend: str = "hf_local"
    llm_model: str = "Qwen/Qwen2.5-3B-Instruct"
    embed_model: str = "BAAI/bge-small-en-v1.5"
    chroma_dir: str = "data/chroma"
    trace_dir: str = "data/traces"
    max_iterations: int = 6
    top_k: int = 4
    sim_threshold: float = 0.35
    tool_timeout_s: int = 30
    enable_multi_agent: bool = False
    tesseract_cmd: str = ""
    api_url: str = "http://localhost:8000"


settings = Settings()
