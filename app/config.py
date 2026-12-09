from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    provedor: Literal["ollama", "azure", "nenhum"] = "ollama"

    ollama_url: str = "http://localhost:11434"
    ollama_modelo_chat: str = "qwen2.5:3b"
    ollama_modelo_embeddings: str = "bge-m3"

    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_api_version: str = "2024-10-21"
    azure_deployment_chat: str = ""
    azure_deployment_embeddings: str = ""

    trechos_no_contexto: int = 4
    cobertura_minima: float = 0.52
    similaridade_minima: float = 0.48

    origens_permitidas: str = "http://localhost:8080,https://lvportfolio.lovable.app"
    limite_por_minuto: int = 20
    banco_metricas: str = "metricas.db"


@lru_cache
def config() -> Config:
    return Config()
